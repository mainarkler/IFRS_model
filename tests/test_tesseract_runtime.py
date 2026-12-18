from core import tesseract_runtime


def test_configure_tesseract_finds_bundled_runtime(tmp_path, monkeypatch):
    root = tmp_path / "tesseract"
    root.mkdir()
    (root / "tesseract.exe").write_bytes(b"test executable")
    (root / "tessdata").mkdir()

    monkeypatch.setattr(tesseract_runtime, "_candidate_roots", lambda: [root])
    executable, tessdata = tesseract_runtime.configure_tesseract()

    assert executable == root / "tesseract.exe"
    assert tessdata == root / "tessdata"
