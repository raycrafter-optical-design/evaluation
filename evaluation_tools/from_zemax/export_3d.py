"""Export Optiland's own 3D view of a system as a web-ready glTF binary and a picture."""

from __future__ import annotations

import base64
import json
import struct
from pathlib import Path

from evaluation_tools.from_zemax import optiland_output


def export_3d(op, res):
    """Use optiland's own VTK 3D viewer, render offscreen, export glTF + PNG.

    Writes ``figs/layout_3d.png`` and ``model.glb`` in the design's ``optiland_analysis/`` folder
    (see ``optiland_output.configure``) and records them in ``res``.
    """
    import vtk
    from optiland.visualization.system.optic_viewer_3d import OpticViewer3D

    v = OpticViewer3D(op)
    ren = v._make_renderer(False)
    v.ren_win.SetOffScreenRendering(1)
    v.ren_win.AddRenderer(ren)
    v.rays.plot(
        ren,
        fields="all",
        wavelengths="all",
        num_rays=12,
        distribution="ring",
        reference=None,
        hide_vignetted=False,
    )
    v.system.plot(ren)
    # optiland meshes each lens face with ~65k vertices; decimate for the web
    actors = ren.GetActors()
    actors.InitTraversal()
    for _ in range(actors.GetNumberOfItems()):
        a = actors.GetNextActor()
        m = a.GetMapper()
        if m is None or m.GetNumberOfInputConnections(0) == 0:
            continue
        tri = vtk.vtkTriangleFilter()
        tri.SetInputConnection(m.GetInputConnection(0, 0))
        tri.Update()
        if tri.GetOutput().GetNumberOfPoints() < 5000:
            continue
        dec = vtk.vtkQuadricDecimation()
        dec.SetInputConnection(tri.GetOutputPort())
        dec.SetTargetReduction(0.97)
        dec.Update()
        clean = vtk.vtkPolyDataNormals()
        clean.SetInputConnection(dec.GetOutputPort())
        clean.Update()
        m.RemoveAllInputConnections(0)
        m.SetInputData(clean.GetOutput())
    v.ren_win.SetSize(1400, 900)
    cam = ren.GetActiveCamera()
    cam.SetPosition(1, 0.6, 0.3)
    cam.SetFocalPoint(0, 0, 0)
    cam.SetViewUp(0, 1, 0)
    ren.ResetCamera()
    v.ren_win.Render()

    w2i = vtk.vtkWindowToImageFilter()
    w2i.SetInput(v.ren_win)
    w2i.Update()
    png = vtk.vtkPNGWriter()
    png.SetFileName(str(optiland_output.FIGS / "layout_3d.png"))
    png.SetInputConnection(w2i.GetOutputPort())
    png.Write()
    res["figs"]["layout_3d_png"] = "figs/layout_3d.png"

    exp = vtk.vtkGLTFExporter()
    exp.SetRenderWindow(v.ren_win)
    exp.InlineDataOn()
    exp.SetFileName(str(optiland_output.OUT / "model.gltf"))
    exp.Write()
    gltf_to_glb(optiland_output.OUT / "model.gltf", optiland_output.OUT / "model.glb")
    (optiland_output.OUT / "model.gltf").unlink()
    res["glb"] = "model.glb"


def gltf_to_glb(src: Path, dst: Path) -> None:
    """Pack a glTF with inline data-URI buffers into one binary .glb."""
    g = json.loads(src.read_text())
    blob = bytearray()
    starts = []
    for b in g["buffers"]:
        data = base64.b64decode(b["uri"].split(",", 1)[1])
        starts.append(len(blob))
        blob += data
        blob += b"\0" * (-len(blob) % 4)
    for bv in g["bufferViews"]:
        bv["byteOffset"] = bv.get("byteOffset", 0) + starts[bv["buffer"]]
        bv["buffer"] = 0
    g["buffers"] = [{"byteLength": len(blob)}]
    js = json.dumps(g, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    total = 12 + 8 + len(js) + 8 + len(blob)
    with open(dst, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))
