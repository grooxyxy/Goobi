"""Goobi Forge: low-roundtrip modeling for MCP over stdio."""

import os, sys

os.environ["OPENBLAS_NUM_THREADS"] = "1"
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from functools import wraps


def controlled(fn):
    @wraps(fn)
    def inner(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except (ValueError, KeyError, RuntimeError, TypeError) as e:
            raise ToolError(str(e)[:680]) from None

    return inner


from mcp.server.mcpserver import Image
from engine import binary, SHA, FUN, require
from project import build, preview, inspect_job, read, revision_dir, palette, VERSION
from kits import kits
from link import send, hermes_client

mcp = MCPServer(
    "Goobi Forge",
    version=VERSION,
    log_level="ERROR",
    instructions="Offline procedural modeling: catalog → build → preview → revise by id. Only send with explicit owner permission and current session/scene/public ID from the separate Goobi connection.",
)


@mcp.tool()
@controlled
def forge_catalog(kit: str = "") -> dict:
    """Get installed engines, kit parameters [default,min,max], paint names and supported geometry commands. No network."""
    require(not kit or kit in kits, "Unknown kit")
    for engine in SHA:
        binary(engine)
    return dict(
        version=VERSION,
        engines={"bob": "1.3", "sculta": "0.5.0 + STEP"},
        kits={k: obj[1] for k, obj in kits.items() if not kit or k == kit},
        paint=list(palette),
        ops=sorted(FUN),
        presets=["senja"],
        units="metres, XYZ Z-up. at=[x,y,z]; yaw degrees.",
        example={
            "project": "Metro",
            "changes": [
                {"id": "Rail", "kit": "track", "params": {"count": 20}},
                {"id": "Coach", "kit": "wagon", "at": [0, -5, 0]},
            ],
        },
    )


def summary(r):
    return {k: v for k, v in r.items() if k != "components"} | {
        "warnings": {
            i: c["warnings"][:2] for i, c in r["components"].items() if c["warnings"]
        },
        "w3d": r["folder"] + "/" + r["project"] + ".w3d",
    }


@mcp.tool()
@controlled
def forge_build(
    project: str,
    changes: list[dict] | None = None,
    base: int = 0,
    preset: str = "",
    remove: list[str] | None = None,
    restore: int = 0,
) -> dict:
    """Commit a batch locally, not to a phone. Set base to latest revision (0 to create). Each change: {id,kit OR pipe,engine?:bob/sculta,step?:bool,params?:numeric dict,at?:[x,y,z],yaw?,scale?,paint?:{part:palette or #RRGGBB}}. Existing IDs accept partial edits. preset='senja' builds a station. restore clones an earlier revision. Each component gets one mesh. Never pass files, imports or arbitrary code."""
    return summary(
        build(
            project, changes or [], base, preset=preset, remove=remove, restore=restore
        )
    )


@mcp.tool()
@controlled
def forge_inspect(project: str, revision: int = 0, component: str = "") -> dict:
    """Read validation results, part names, bounds (Goobi XYZ Y-up), volume, shells, holes, STEP and W3D paths. Query a component for its parameters."""
    r = inspect_job(project, revision)
    d = revision_dir(project, r["revision"])
    spec = read(d, "recipe.json")["parts"]
    require(not component or component in spec, "Unknown id")
    parts = {}
    for i, c in r["components"].items():
        if component and i != component:
            continue
        parts[i] = {
            k: c[k]
            for k in [
                "engine",
                "points",
                "triangles",
                "volume",
                "bbox",
                "shells",
                "holes",
            ]
        }
        if (d / (i + ".step")).exists():
            parts[i]["step"] = str(d / (i + ".step"))
        if component:
            parts[i].update(
                slots=list(c["materials"]),
                parts=c["parts"],
                recipe=spec[i],
                file=str(d / (i + ".pipe")),
            )
    return summary(r) | dict(components=parts)


@mcp.tool(structured_output=False)
@controlled
def forge_preview(
    project: str, revision: int = 0, view: str = "auto", quality: str = "draft"
) -> Image:
    """Actual offline PNG from Bob; not an Android screenshot. draft → review → final. Views: auto,iso,front,top,left,right; Senja: platform,rail,side. Use draft for interactive work."""
    return Image(path=preview(project, revision, view, quality))


@mcp.tool()
@controlled
def forge_send(
    project: str,
    revision: int,
    action: str,
    session: str,
    scene_id: int,
    fingerprint: str,
    confirm: bool = False,
    position: list[float] | None = None,
    lights: bool = False,
) -> dict:
    """MODIFIES Goobi on the paired phone. Owner-authorized, one time only. Read Goobi bridge & scene first. Provide exact public fingerprint, live session, scene_id, latest revision, confirm=true. create: new collection, optional position [x,depth,height] and point lights. update: only changed components on last linked 0.6 collection, same IDs and session. No blind retry. Save on phone."""
    require("--hermes" in sys.argv and confirm, "Sending disabled or not confirmed")
    return send(
        hermes_client(),
        project,
        revision,
        action,
        session,
        scene_id,
        fingerprint,
        confirm,
        position,
        lights,
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
