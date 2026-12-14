from modules.three_d.renderer import BlenderRenderer, RenderConfigError
import pytest

def test_validate_requires_fields():
    with pytest.raises(RenderConfigError): BlenderRenderer.validate({})

def test_validate_rejects_missing_character(tmp_path):
    with pytest.raises(RenderConfigError,match="does not exist"):
        BlenderRenderer.validate({"character":str(tmp_path/"missing.glb"),"output":str(tmp_path/"out.mp4")})

def test_validate_rejects_unsupported_character(tmp_path):
    model=tmp_path/"model.obj"; model.write_text("mesh")
    with pytest.raises(RenderConfigError,match="must be"):
        BlenderRenderer.validate({"character":str(model),"output":str(tmp_path/"out.mp4")})

def test_validate_accepts_rigged_asset_path(tmp_path):
    model=tmp_path/"character.glb"; model.write_bytes(b"glTF")
    character,output=BlenderRenderer.validate({"character":str(model),"output":str(tmp_path/"episode.mp4")})
    assert character==model and output.name=="episode.mp4"

def test_render_requires_blender(tmp_path,monkeypatch):
    model=tmp_path/"character.glb"; model.write_bytes(b"glTF")
    monkeypatch.setattr("modules.three_d.renderer.shutil.which",lambda _:None)
    renderer=BlenderRenderer(blender_path=None)
    with pytest.raises(RuntimeError,match="Blender was not found"):
        renderer.render({"character":str(model),"output":str(tmp_path/"out.mp4")})
