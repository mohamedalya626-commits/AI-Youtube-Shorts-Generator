import unittest
from pathlib import Path
from modules.three_d.renderer import BlenderRenderer, RenderConfigError

class BlenderRendererTests(unittest.TestCase):
    def test_validate_requires_fields(self):
        with self.assertRaises(RenderConfigError):
            BlenderRenderer.validate({})

    def test_validate_rejects_missing_character(self):
        with self.assertRaisesRegex(RenderConfigError, "does not exist"):
            BlenderRenderer.validate({"character":"/tmp/no-such-character.glb","output":"/tmp/out.mp4"})

    def test_validate_rejects_unsupported_character(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            model=Path(folder)/"model.obj"; model.write_text("mesh")
            with self.assertRaisesRegex(RenderConfigError, "must be"):
                BlenderRenderer.validate({"character":str(model),"output":str(Path(folder)/"out.mp4")})

    def test_validate_accepts_rigged_asset_path(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            model=Path(folder)/"character.glb"; model.write_bytes(b"glTF")
            character,output=BlenderRenderer.validate({"character":str(model),"output":str(Path(folder)/"episode.mp4")})
            self.assertEqual(character,model)
            self.assertEqual(output.name,"episode.mp4")

    def test_render_requires_blender(self):
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder:
            model=Path(folder)/"character.glb"; model.write_bytes(b"glTF")
            renderer=BlenderRenderer(blender_path=None)
            with patch("modules.three_d.renderer.shutil.which",return_value=None):
                with self.assertRaisesRegex(RuntimeError,"Blender was not found"):
                    renderer.render({"character":str(model),"output":str(Path(folder)/"out.mp4")})

if __name__ == "__main__":
    unittest.main()
