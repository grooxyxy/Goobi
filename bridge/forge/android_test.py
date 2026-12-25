"""Runs only within android_e2e.py against the disposable emulator."""

import os, asyncio, tempfile, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import build
from link import send


async def verify_forge(call, ids):
    assert os.environ["ANDROID_SERIAL"].startswith("emulator-")
    loop = asyncio.get_running_loop()
    commits = []

    def rpc(name, args):
        if name == "goobi_asset_commit":
            commits.append(1)
        return asyncio.run_coroutine_threadsafe(call(name[6:], args), loop).result(
            timeout=45
        )

    async def slots(o):
        return (await call("materials", {**ids, "objectId": o}))["slots"]

    with tempfile.TemporaryDirectory() as tmp:
        os.environ["GOOBI_WORK"] = tmp
        a = await asyncio.to_thread(build, "Senja", [], preset="senja")
        status = await call("bridge_status")
        scene = await call("scene")
        assert scene["forgeVersion"] == 1
        print("Forge live support confirmed", a["points"], a["triangles"], flush=True)
        args = (ids["session"], ids["sceneId"], status["fingerprint"], True)
        obj = await asyncio.to_thread(
            send, rpc, "Senja", 1, "create", *args, lights=True
        )
        assert (
            obj["triangles"] == a["triangles"]
            and obj["lights"] == 4
            and obj["textureQueued"]
            and obj["forgeRevision"]
        )
        print("PASS actual station upload", obj, flush=True)
        mesh = obj["ids"]
        rail = mesh["Rel"]
        train = mesh["Gerbong"]
        old = await call("scene")
        old_at = {o["objectId"]: o for o in old["objects"]}
        # Resource linking happens after filling the meshes. Its internal version
        # change must not look like a user edit, even with non-mesh children.
        lights = [o for o in old_at.values() if o["parentId"] == obj["root"] and o["objectId"] not in mesh.values()]
        assert len(lights) == 4 and all(o["type"] != "mesh" for o in lights)
        rail_before = await slots(rail)
        assert any(p["textured"] for p in await slots(mesh["Arah"]))
        await asyncio.to_thread(
            build,
            "Senja",
            [
                dict(id="Rel", params={"count": 50}),
                dict(
                    id="Gerbong",
                    params={"door_width": 1.23},
                    paint={"doors": "#AA0033"},
                ),
            ],
            1,
        )
        patch = await asyncio.to_thread(send, rpc, "Senja", 2, "update", *args)
        assert (
            patch["ids"] == mesh
            and set(patch["updated"]) == {"Gerbong", "Rel"}
            and patch["forgeRevision"] != obj["forgeRevision"]
        )
        changed = {o["objectId"]: o for o in (await call("scene"))["objects"]}
        assert (
            old_at.keys() == changed.keys()
            and changed[rail]["triangles"] < old_at[rail]["triangles"]
        )
        assert all(old_at[i] == changed[i] for i in old_at if i not in (rail, train))
        assert "#AA0033" in {s["color"] for s in await slots(train)}
        assert (await asyncio.to_thread(send, rpc, "Senja", 2, "update", *args))[
            "bytes"
        ] == 0 and len(commits) == 2
        print(
            "PASS changed geometry + paint, same IDs, preserved others, no-op",
            patch["bytes"],
            flush=True,
        )
        await asyncio.to_thread(build, "Senja", [], 2, restore=1)
        back = await asyncio.to_thread(send, rpc, "Senja", 3, "update", *args)
        assert back["ids"] == mesh
        restored = {o["objectId"]: o for o in (await call("scene"))["objects"]}
        assert restored == old_at, "Restore changed IDs, transforms or geometry counts"
        assert [s["color"] for s in await slots(rail)] == [s["color"] for s in rail_before]
        assert "#AA0033" not in {s["color"] for s in await slots(train)}
        print("PASS restore revision", flush=True)
        await call(
            "material", {**ids, "objectId": train, "slot": 0, "color": "#334455"}
        )
        await asyncio.to_thread(
            build, "Senja", [dict(id="Rel", params={"count": 42}), dict(id="Gerbong", params={"door_width": 1.21})], 3
        )
        try:
            await asyncio.to_thread(send, rpc, "Senja", 4, "update", *args)
        except RuntimeError as e:
            assert "FORGE_CONFLICT" in str(e), str(e)
        else:
            raise AssertionError("Concurrent material edit overwritten")
        assert (await slots(train))[0]["color"] == "#334455"
        assert {o["objectId"]: o for o in (await call("scene"))["objects"]} == restored, "Partial update on conflict"
        print("PASS rejected stale edit without overwriting material", flush=True)
