"""Transfer typed geometry through the already authorised Goobi connection."""

import os, re, hashlib, base64, struct, json, functools
from project import (
    directory,
    locked,
    inspect_job,
    package,
    save,
    read,
    ga,
    require,
    key,
)


@functools.lru_cache(maxsize=1)
def hermes_client():
    from tools.mcp import discover_mcp_tools
    from tools.registry import registry

    names = discover_mcp_tools(["Goobi"])
    table = {}
    allowed = [
        "goobi_guide",
        "goobi_bridge_status",
        "goobi_scene",
        "goobi_materials",
        *ga.FEATURES,
    ]
    for n in allowed:
        matches = [t for t in names if t in ("mcp__Goobi__" + n, "mcp_Goobi_" + n)]
        require(
            len(matches) == 1, "Goobi not configured in this Hermes environment: " + n
        )
        table[n] = matches[0]

    def call(name, args):
        obj = registry.dispatch(table[name], args)
        for _ in range(4):
            if isinstance(obj, str):
                obj = json.loads(obj)
            elif isinstance(obj, dict) and "result" in obj:
                obj = obj["result"]
            elif isinstance(obj, dict) and "content" in obj:
                obj = obj["content"][0]["text"]
            else:
                break
        require(
            isinstance(obj, dict) and "error" not in obj,
            "Goobi rejected " + name + "; refresh scene before retrying",
        )
        return obj

    return call


def _snapshot(o):
    return {
        k: o.get(k)
        for k in [
            "objectId",
            "parentId",
            "name",
            "type",
            "position",
            "rotation",
            "scale",
            "triangles",
            "materialSlots",
            "uv",
        ]
    }


def send(
    call,
    project,
    revision,
    action,
    session,
    scene_id,
    fingerprint,
    confirm=False,
    position=None,
    lights=False,
):
    require(
        confirm is True and action in ("create", "update"),
        "Explicitly confirm create or update on the selected device",
    )
    require(
        re.fullmatch("[0-9a-f]{64}", fingerprint)
        and re.fullmatch("[0-9a-f-]{36}", session),
        "Expected public device id and live MCP session",
    )
    require(
        type(revision) == int
        and revision >= 1
        and type(scene_id) == int
        and scene_id > 0,
        "Pin revision and scene ID",
    )
    require(
        position is None
        or (
            action == "create"
            and len(position) == 3
            and all(type(v) in (float, int) and abs(v) <= 10000 for v in position)
        ),
        "Position only valid at creation",
    )
    d = directory(project)
    with locked(d):
        report = inspect_job(project, revision)
        require(
            inspect_job(project)["revision"] == revision,
            "Not the latest project revision",
        )
        call("goobi_guide", {})
        status = call("goobi_bridge_status", {})
        require(
            status.get("paired")
            and status.get("fingerprint") == fingerprint
            and status.get("session") == session
            and status.get("androidEditorConnected")
            and status.get("canEdit"),
            "Device, connection or edit permission changed",
        )
        ids = dict(session=session, sceneId=scene_id)

        def scene():
            s = call("goobi_scene", {})
            require(
                all(s.get(k) == v for k, v in ids.items())
                and s.get("canEdit")
                and not s["truncated"]
                and ga.FEATURES <= set(s["features"]),
                "Scene or permission changed",
            )
            return s, {o["objectId"]: o for o in s["objects"]}

        s, before = scene()
        native = s.get("forgeVersion") == 1
        handle = key([session, scene_id, fingerprint])
        stamp = d / ("live-" + handle + ".json")
        prev = read(d, stamp.name) if stamp.exists() else None
        require(
            not (d / "uncertain").exists(),
            "Unresolved commit. Inspect scene and reconcile journal manually; do not add again",
        )
        rows = report["components"]
        signatures = {i: row["digest"] for i, row in rows.items()}
        names = list(rows)
        update = action == "update"
        if update:
            require(
                native and prev and prev.get("forgeRevision"),
                "Update needs the linked 0.6 collection in this session",
            )
            require(
                not lights and set(signatures) == set(prev["signatures"]),
                "Update keeps lights and component IDs. Change kit parameters inside the same component.",
            )
            require(
                prev["root"] in before
                and all(
                    _snapshot(before.get(x["objectId"], {})) == x
                    for x in prev["snapshot"]
                ),
                "An object changed in Goobi; reconcile first",
            )
            names = [i for i in names if signatures[i] != prev["signatures"][i]]
            if not names:
                return dict(status="unchanged", root=prev["root"], bytes=0, updated=[])
            targets = [prev["ids"][i] for i in names]
            blob = package(project, revision, keys=names)
            blob = (
                b"GBP1"
                + blob[4:]
                + struct.pack(
                    "<" + "I" * (2 + len(targets)),
                    prev["root"],
                    prev["forgeRevision"],
                    *targets,
                )
            )
        else:
            require(prev is None, "Already linked; use update, not a second create")
            require(
                not any(
                    o["name"] == project and o["type"] == "collection"
                    for o in before.values()
                ),
                "Collection name in use; do not duplicate",
            )
            blob = package(project, revision, lights=lights)
            if not lights:
                require(
                    hashlib.sha256(blob).hexdigest() == report["sha256"],
                    "Package changed",
                )
            if native:
                blob = b"GBF1" + blob[4:]
        nm, np, nl = struct.unpack_from("3B", blob, 5 + blob[4])
        require(
            len(blob) <= ga.LIMIT
            and np == len(names)
            and (update or len(before) + np + nl + 1 <= 64),
            "Scene or transfer too large",
        )
        digest = hashlib.sha256(blob).hexdigest()

        def step(which, **args):
            res = call("goobi_asset_" + which, {**ids, **args})
            require(res["session"] == session, "Session changed")
            return res

        b = step(
            "begin", bytes=len(blob), sha256=digest, position=position or [0, 0, 0]
        )
        transfer = b["transfer"]
        size = min(b.get("maxChunk", 196608), 196608)
        try:
            require(b["offset"] == 0 and size >= 1, "Bad start offset")
            for pos in range(0, len(blob), size):
                chunk = blob[pos : pos + size]
                ret = step(
                    "chunk",
                    offset=pos,
                    transfer=transfer,
                    data=base64.b64encode(chunk).decode("ascii"),
                )
                require(ret["offset"] == pos + len(chunk), "Invalid next offset")
        except Exception:
            try:
                step("cancel", transfer=transfer)
            except Exception:
                pass
            raise
        save(
            d,
            "uncertain",
            dict(
                action=action,
                sha256=digest,
                revision=revision,
                changed=names,
                before=list(before),
            ),
        )
        try:
            result = step("commit", transfer=transfer)
            _, after = scene()
            root = result["object"]["objectId"]
            require(
                result["sha256"] == digest
                and (result["meshes"], result["materials"], result["lights"])
                == (np, nm, nl),
                "Package mismatch",
            )
            require(
                not native
                or (result.get("patched") == update and result.get("forgeRevision")),
                "Unexpected commit mode",
            )
            require(
                root in after
                and after[root]["type"] == "collection"
                and after[root]["name"] == project,
                "Wrong root",
            )
            if update:
                require(
                    root == prev["root"] and set(after) == set(before),
                    "Patch created or removed an object",
                )
            else:
                require(
                    root not in before and len(after) == len(before) + 1 + np + nl,
                    "Duplicate or missing objects",
                )
            for oid, old in before.items():
                if update and oid in targets:
                    continue
                require(
                    oid in after and _snapshot(after[oid]) == _snapshot(old),
                    "Previous object changed",
                )
            objs = {
                o["name"]: o
                for o in after.values()
                if o["type"] == "mesh" and o["parentId"] == root
            }
            require(set(objs) == set(rows), "Component names mismatch")
            for i in names:
                row = objs[i]
                require(
                    row["triangles"] == rows[i]["triangles"]
                    and len(rows[i]["materials"]) == row["materialSlots"],
                    "Geometry readback mismatch",
                )
                if update:
                    require(row["objectId"] == prev["ids"][i], "Mesh identity changed")
            require(
                sum(objs[i]["triangles"] for i in names) == result["triangles"],
                "Total triangles mismatch",
            )
            for i in dict.fromkeys(
                [names[0], next((k for k in names if objs[k]["uv"]), names[-1])]
            ):
                slots = call(
                    "goobi_materials", {**ids, "objectId": objs[i]["objectId"]}
                )["slots"]
                require(len(slots) == len(rows[i]["materials"]), "Wrong material count")
                if any("texture" in m for m in rows[i]["materials"].values()):
                    require(any(q["textured"] for q in slots), "Texture was not queued")
            link = dict(
                root=root,
                revision=revision,
                forgeRevision=result.get("forgeRevision"),
                ids={i: o["objectId"] for i, o in objs.items()},
                signatures=signatures,
                snapshot=[_snapshot(after[root]), *map(_snapshot, objs.values())],
            )
            save(d, stamp.name + ".new", link)
            os.replace(str(stamp) + ".new", stamp)
            (d / "uncertain").unlink()
        except Exception as e:
            try:
                scene()
            except Exception:
                pass
            raise RuntimeError(
                "Commit not confirmed. See journal, never repeat automatically: "
                + str(e)[:145]
            ) from None
        return dict(
            status="updated" if update else "created",
            root=root,
            revision=revision,
            forgeRevision=result.get("forgeRevision"),
            updated=names,
            ids=link["ids"],
            bytes=len(blob),
            triangles=result["triangles"],
            materials=nm,
            lights=nl,
            textureQueued=result["textureQueued"],
            save="Save in Goobi",
        )
