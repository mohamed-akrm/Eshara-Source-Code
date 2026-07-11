import json
from pathlib import Path

from app.services.avatar_generator import AvatarGenerator


class FakeMotionRenderer:
    def __init__(self) -> None:
        self.motion_paths: list[Path] = []

    def render_sequence(self, motion_paths: list[Path], output_path: Path) -> None:
        self.motion_paths = motion_paths
        output_path.write_bytes(b"motion-avatar")


def test_avatar_generator_reports_missing_clips(tmp_path: Path) -> None:
    generator = AvatarGenerator(
        clip_dir=tmp_path / "clips",
        output_dir=tmp_path / "outputs",
        dictionary_path=tmp_path / "dictionary.json",
    )

    result = generator.generate(["I", "WANT"], job_id="demo_001")

    assert result["status"] == "missing_clips"
    assert result["missing_clips"] == ["I", "WANT"]
    assert result["output_path"] is None


def test_avatar_generator_stitches_when_all_clips_exist(tmp_path: Path, monkeypatch) -> None:
    clip_dir = tmp_path / "clips"
    output_dir = tmp_path / "outputs"
    clip_dir.mkdir()
    for gloss in ["I", "WANT", "GO", "SCHOOL"]:
        (clip_dir / f"{gloss}.mp4").write_bytes(b"demo")

    def fake_stitch(clip_paths: list[Path], output_path: Path) -> None:
        assert [path.name for path in clip_paths] == ["I.mp4", "WANT.mp4", "GO.mp4", "SCHOOL.mp4"]
        output_path.write_bytes(b"stitched")

    generator = AvatarGenerator(clip_dir=clip_dir, output_dir=output_dir, dictionary_path=tmp_path / "dictionary.json")
    monkeypatch.setattr(generator, "_stitch_clips", fake_stitch)

    result = generator.generate(["I", "WANT", "GO", "SCHOOL"], job_id="demo_001")

    assert result["status"] == "completed"
    assert result["missing_clips"] == []
    assert result["output_path"] == str(output_dir / "demo_001" / "avatar.mp4")
    assert (output_dir / "demo_001" / "avatar.mp4").read_bytes() == b"stitched"


def test_avatar_generator_uses_dictionary_clip_path_when_available(tmp_path: Path, monkeypatch) -> None:
    clip_dir = tmp_path / "clips"
    output_dir = tmp_path / "outputs"
    clip_dir.mkdir()
    dictionary_path = tmp_path / "dictionary.json"
    mapped_clip = clip_dir / "source_class.mp4"
    mapped_clip.write_bytes(b"demo")
    dictionary_path.write_text(
        '{"SOURCE_GLOSS": {"gloss": "SOURCE_GLOSS", "clip_path": "' + str(mapped_clip).replace("\\", "\\\\") + '"}}',
        encoding="utf-8",
    )

    def fake_stitch(clip_paths: list[Path], output_path: Path) -> None:
        assert clip_paths == [mapped_clip]
        output_path.write_bytes(b"stitched")

    generator = AvatarGenerator(
        clip_dir=clip_dir,
        output_dir=output_dir,
        dictionary_path=dictionary_path,
    )
    monkeypatch.setattr(generator, "_stitch_clips", fake_stitch)

    result = generator.generate(["SOURCE_GLOSS"], job_id="mapped")

    assert result["status"] == "completed"
    assert result["missing_clips"] == []


def test_avatar_generator_defaults_to_real_clip_path_when_avatar_clip_path_exists(tmp_path: Path, monkeypatch) -> None:
    clip_dir = tmp_path / "clips"
    avatar_clip_dir = tmp_path / "avatar_clips"
    output_dir = tmp_path / "outputs"
    clip_dir.mkdir()
    avatar_clip_dir.mkdir()
    dictionary_path = tmp_path / "dictionary.json"
    source_clip = clip_dir / "source.mp4"
    avatar_clip = avatar_clip_dir / "HELLO.mp4"
    source_clip.write_bytes(b"person")
    avatar_clip.write_bytes(b"skeleton")
    dictionary_path.write_text(
        json.dumps(
            {
                "مرحبا": {
                    "gloss": "HELLO",
                    "clip_path": str(source_clip),
                    "avatar_clip_path": str(avatar_clip),
                }
            }
        ),
        encoding="utf-8",
    )

    def fake_stitch(clip_paths: list[Path], output_path: Path) -> None:
        assert clip_paths == [source_clip]
        output_path.write_bytes(b"stitched")

    generator = AvatarGenerator(
        clip_dir=clip_dir,
        output_dir=output_dir,
        dictionary_path=dictionary_path,
    )
    monkeypatch.setattr(generator, "_stitch_clips", fake_stitch)

    result = generator.generate(["HELLO"], job_id="skeleton")

    assert result["status"] == "completed"
    assert result["missing_clips"] == []


def test_avatar_generator_uses_avatar_clip_path_in_skeleton_mode(tmp_path: Path, monkeypatch) -> None:
    clip_dir = tmp_path / "clips"
    avatar_clip_dir = tmp_path / "avatar_clips"
    output_dir = tmp_path / "outputs"
    clip_dir.mkdir()
    avatar_clip_dir.mkdir()
    dictionary_path = tmp_path / "dictionary.json"
    source_clip = clip_dir / "source.mp4"
    avatar_clip = avatar_clip_dir / "HELLO.mp4"
    source_clip.write_bytes(b"person")
    avatar_clip.write_bytes(b"skeleton")
    dictionary_path.write_text(
        json.dumps(
            {
                "مرحبا": {
                    "gloss": "HELLO",
                    "clip_path": str(source_clip),
                    "avatar_clip_path": str(avatar_clip),
                }
            }
        ),
        encoding="utf-8",
    )

    def fake_stitch(clip_paths: list[Path], output_path: Path) -> None:
        assert clip_paths == [avatar_clip]
        output_path.write_bytes(b"stitched")

    generator = AvatarGenerator(
        clip_dir=clip_dir,
        output_dir=output_dir,
        dictionary_path=dictionary_path,
    )
    monkeypatch.setattr(generator, "_stitch_clips", fake_stitch)

    result = generator.generate(["HELLO"], job_id="skeleton", render_mode="skeleton")

    assert result["status"] == "completed"
    assert result["missing_clips"] == []


def test_avatar_generator_uses_clean_clip_path_in_clean_real_mode(tmp_path: Path, monkeypatch) -> None:
    clip_dir = tmp_path / "clips"
    clean_clip_dir = tmp_path / "clean_clips"
    output_dir = tmp_path / "outputs"
    clip_dir.mkdir()
    clean_clip_dir.mkdir()
    dictionary_path = tmp_path / "dictionary.json"
    source_clip = clip_dir / "source.mp4"
    clean_clip = clean_clip_dir / "HELLO.mp4"
    source_clip.write_bytes(b"person")
    clean_clip.write_bytes(b"clean")
    dictionary_path.write_text(
        json.dumps(
            {
                "مرحبا": {
                    "gloss": "HELLO",
                    "clip_path": str(source_clip),
                    "clean_clip_path": str(clean_clip),
                }
            }
        ),
        encoding="utf-8",
    )

    def fake_stitch(clip_paths: list[Path], output_path: Path) -> None:
        assert clip_paths == [clean_clip]
        output_path.write_bytes(b"stitched")

    generator = AvatarGenerator(
        clip_dir=clip_dir,
        output_dir=output_dir,
        dictionary_path=dictionary_path,
    )
    monkeypatch.setattr(generator, "_stitch_clips", fake_stitch)

    result = generator.generate(["HELLO"], job_id="clean", render_mode="clean_real")

    assert result["status"] == "completed"
    assert result["missing_clips"] == []


def test_avatar_generator_clean_real_falls_back_to_clip_path_when_clean_clip_missing(
    tmp_path: Path,
    monkeypatch,
) -> None:
    clip_dir = tmp_path / "clips"
    clean_clip_dir = tmp_path / "clean_clips"
    output_dir = tmp_path / "outputs"
    clip_dir.mkdir()
    clean_clip_dir.mkdir()
    dictionary_path = tmp_path / "dictionary.json"
    source_clip = clip_dir / "source.mp4"
    missing_clean_clip = clean_clip_dir / "HELLO.mp4"
    source_clip.write_bytes(b"person")
    dictionary_path.write_text(
        json.dumps(
            {
                "مرحبا": {
                    "gloss": "HELLO",
                    "clip_path": str(source_clip),
                    "clean_clip_path": str(missing_clean_clip),
                }
            }
        ),
        encoding="utf-8",
    )

    def fake_stitch(clip_paths: list[Path], output_path: Path) -> None:
        assert clip_paths == [source_clip]
        output_path.write_bytes(b"stitched")

    generator = AvatarGenerator(
        clip_dir=clip_dir,
        output_dir=output_dir,
        dictionary_path=dictionary_path,
    )
    monkeypatch.setattr(generator, "_stitch_clips", fake_stitch)

    result = generator.generate(["HELLO"], job_id="clean-fallback", render_mode="clean_real")

    assert result["status"] == "completed"
    assert result["missing_clips"] == []


def test_avatar_generator_uses_avatar_dictionary_overlay(tmp_path: Path, monkeypatch) -> None:
    clip_dir = tmp_path / "clips"
    avatar_clip_dir = tmp_path / "avatar_clips"
    output_dir = tmp_path / "outputs"
    clip_dir.mkdir()
    avatar_clip_dir.mkdir()
    dictionary_path = tmp_path / "dictionary.json"
    avatar_dictionary_path = tmp_path / "avatar_dictionary.json"
    source_clip = clip_dir / "source.mp4"
    avatar_clip = avatar_clip_dir / "HELLO.mp4"
    source_clip.write_bytes(b"person")
    avatar_clip.write_bytes(b"skeleton")
    dictionary_path.write_text(
        json.dumps({"مرحبا": {"gloss": "HELLO", "clip_path": str(source_clip)}}),
        encoding="utf-8",
    )
    avatar_dictionary_path.write_text(
        json.dumps({"مرحبا": {"gloss": "HELLO", "avatar_clip_path": str(avatar_clip)}}),
        encoding="utf-8",
    )

    def fake_stitch(clip_paths: list[Path], output_path: Path) -> None:
        assert clip_paths == [avatar_clip]
        output_path.write_bytes(b"stitched")

    generator = AvatarGenerator(
        clip_dir=clip_dir,
        output_dir=output_dir,
        dictionary_path=dictionary_path,
        avatar_dictionary_path=avatar_dictionary_path,
    )
    monkeypatch.setattr(generator, "_stitch_clips", fake_stitch)

    result = generator.generate(["HELLO"], job_id="skeleton-overlay", render_mode="skeleton")

    assert result["status"] == "completed"
    assert result["missing_clips"] == []


def test_avatar_generator_uses_clean_dictionary_overlay_in_clean_real_mode(tmp_path: Path, monkeypatch) -> None:
    clip_dir = tmp_path / "clips"
    clean_clip_dir = tmp_path / "clean_clips"
    output_dir = tmp_path / "outputs"
    clip_dir.mkdir()
    clean_clip_dir.mkdir()
    dictionary_path = tmp_path / "dictionary.json"
    clean_dictionary_path = tmp_path / "clean_dictionary.json"
    source_clip = clip_dir / "source.mp4"
    clean_clip = clean_clip_dir / "HELLO.mp4"
    source_clip.write_bytes(b"person")
    clean_clip.write_bytes(b"clean")
    dictionary_path.write_text(
        json.dumps({"مرحبا": {"gloss": "HELLO", "clip_path": str(source_clip)}}),
        encoding="utf-8",
    )
    clean_dictionary_path.write_text(
        json.dumps({"مرحبا": {"gloss": "HELLO", "clean_clip_path": str(clean_clip)}}),
        encoding="utf-8",
    )

    def fake_stitch(clip_paths: list[Path], output_path: Path) -> None:
        assert clip_paths == [clean_clip]
        output_path.write_bytes(b"stitched")

    generator = AvatarGenerator(
        clip_dir=clip_dir,
        output_dir=output_dir,
        dictionary_path=dictionary_path,
        clean_dictionary_path=clean_dictionary_path,
    )
    monkeypatch.setattr(generator, "_stitch_clips", fake_stitch)

    result = generator.generate(["HELLO"], job_id="clean-overlay", render_mode="clean_real")

    assert result["status"] == "completed"
    assert result["missing_clips"] == []


def test_avatar_generator_uses_avatar_motion_path_in_avatar_mode(tmp_path: Path) -> None:
    clip_dir = tmp_path / "clips"
    motion_dir = tmp_path / "avatar_motions"
    output_dir = tmp_path / "outputs"
    clip_dir.mkdir()
    motion_dir.mkdir()
    dictionary_path = tmp_path / "dictionary.json"
    source_clip = clip_dir / "source.mp4"
    motion_path = motion_dir / "HELLO.json"
    source_clip.write_bytes(b"person")
    motion_path.write_text('{"gloss":"HELLO","fps":30,"frames":[]}', encoding="utf-8")
    dictionary_path.write_text(
        json.dumps(
            {
                "مرحبا": {
                    "gloss": "HELLO",
                    "clip_path": str(source_clip),
                    "avatar_motion_path": str(motion_path),
                }
            }
        ),
        encoding="utf-8",
    )
    motion_renderer = FakeMotionRenderer()
    generator = AvatarGenerator(
        clip_dir=clip_dir,
        output_dir=output_dir,
        dictionary_path=dictionary_path,
        avatar_motion_renderer=motion_renderer,
    )

    result = generator.generate(["HELLO"], job_id="avatar", render_mode="avatar")

    assert result["status"] == "completed"
    assert result["missing_clips"] == []
    assert motion_renderer.motion_paths == [motion_path]
    assert (output_dir / "avatar" / "avatar.mp4").read_bytes() == b"motion-avatar"


def test_avatar_generator_avatar_mode_falls_back_to_clean_clip_when_motion_missing(
    tmp_path: Path,
    monkeypatch,
) -> None:
    clip_dir = tmp_path / "clips"
    clean_clip_dir = tmp_path / "clean_clips"
    motion_dir = tmp_path / "avatar_motions"
    output_dir = tmp_path / "outputs"
    clip_dir.mkdir()
    clean_clip_dir.mkdir()
    motion_dir.mkdir()
    dictionary_path = tmp_path / "dictionary.json"
    source_clip = clip_dir / "source.mp4"
    clean_clip = clean_clip_dir / "HELLO.mp4"
    missing_motion = motion_dir / "HELLO.json"
    source_clip.write_bytes(b"person")
    clean_clip.write_bytes(b"clean")
    dictionary_path.write_text(
        json.dumps(
            {
                "مرحبا": {
                    "gloss": "HELLO",
                    "clip_path": str(source_clip),
                    "clean_clip_path": str(clean_clip),
                    "avatar_motion_path": str(missing_motion),
                }
            }
        ),
        encoding="utf-8",
    )

    def fake_stitch(clip_paths: list[Path], output_path: Path) -> None:
        assert clip_paths == [clean_clip]
        output_path.write_bytes(b"stitched")

    generator = AvatarGenerator(
        clip_dir=clip_dir,
        output_dir=output_dir,
        dictionary_path=dictionary_path,
        avatar_motion_renderer=FakeMotionRenderer(),
    )
    monkeypatch.setattr(generator, "_stitch_clips", fake_stitch)

    result = generator.generate(["HELLO"], job_id="avatar-fallback", render_mode="avatar")

    assert result["status"] == "completed"
    assert result["missing_clips"] == []


def test_avatar_generator_avatar_mode_falls_back_to_clip_path_when_motion_and_clean_missing(
    tmp_path: Path,
    monkeypatch,
) -> None:
    clip_dir = tmp_path / "clips"
    clean_clip_dir = tmp_path / "clean_clips"
    motion_dir = tmp_path / "avatar_motions"
    output_dir = tmp_path / "outputs"
    clip_dir.mkdir()
    clean_clip_dir.mkdir()
    motion_dir.mkdir()
    dictionary_path = tmp_path / "dictionary.json"
    source_clip = clip_dir / "source.mp4"
    missing_clean = clean_clip_dir / "HELLO.mp4"
    missing_motion = motion_dir / "HELLO.json"
    source_clip.write_bytes(b"person")
    dictionary_path.write_text(
        json.dumps(
            {
                "مرحبا": {
                    "gloss": "HELLO",
                    "clip_path": str(source_clip),
                    "clean_clip_path": str(missing_clean),
                    "avatar_motion_path": str(missing_motion),
                }
            }
        ),
        encoding="utf-8",
    )

    def fake_stitch(clip_paths: list[Path], output_path: Path) -> None:
        assert clip_paths == [source_clip]
        output_path.write_bytes(b"stitched")

    generator = AvatarGenerator(
        clip_dir=clip_dir,
        output_dir=output_dir,
        dictionary_path=dictionary_path,
        avatar_motion_renderer=FakeMotionRenderer(),
    )
    monkeypatch.setattr(generator, "_stitch_clips", fake_stitch)

    result = generator.generate(["HELLO"], job_id="avatar-real-fallback", render_mode="avatar")

    assert result["status"] == "completed"
    assert result["missing_clips"] == []


def test_avatar_generator_ignores_avatar_dictionary_overlay_in_real_mode(tmp_path: Path, monkeypatch) -> None:
    clip_dir = tmp_path / "clips"
    avatar_clip_dir = tmp_path / "avatar_clips"
    output_dir = tmp_path / "outputs"
    clip_dir.mkdir()
    avatar_clip_dir.mkdir()
    dictionary_path = tmp_path / "dictionary.json"
    avatar_dictionary_path = tmp_path / "avatar_dictionary.json"
    source_clip = clip_dir / "source.mp4"
    avatar_clip = avatar_clip_dir / "HELLO.mp4"
    source_clip.write_bytes(b"person")
    avatar_clip.write_bytes(b"skeleton")
    dictionary_path.write_text(
        json.dumps({"مرحبا": {"gloss": "HELLO", "clip_path": str(source_clip)}}),
        encoding="utf-8",
    )
    avatar_dictionary_path.write_text(
        json.dumps({"مرحبا": {"gloss": "HELLO", "avatar_clip_path": str(avatar_clip)}}),
        encoding="utf-8",
    )

    def fake_stitch(clip_paths: list[Path], output_path: Path) -> None:
        assert clip_paths == [source_clip]
        output_path.write_bytes(b"stitched")

    generator = AvatarGenerator(
        clip_dir=clip_dir,
        output_dir=output_dir,
        dictionary_path=dictionary_path,
        avatar_dictionary_path=avatar_dictionary_path,
    )
    monkeypatch.setattr(generator, "_stitch_clips", fake_stitch)

    result = generator.generate(["HELLO"], job_id="real-overlay")

    assert result["status"] == "completed"
    assert result["missing_clips"] == []


def test_avatar_generator_reports_missing_dictionary_clip_path(tmp_path: Path) -> None:
    dictionary_path = tmp_path / "dictionary.json"
    dictionary_path.write_text(
        '{"SOURCE_GLOSS": {"gloss": "SOURCE_GLOSS", "clip_path": "clips/missing.mp4"}}',
        encoding="utf-8",
    )
    generator = AvatarGenerator(
        clip_dir=tmp_path / "clips",
        output_dir=tmp_path / "outputs",
        dictionary_path=dictionary_path,
    )

    result = generator.generate(["SOURCE_GLOSS"], job_id="missing")

    assert result["status"] == "missing_clips"
    assert result["missing_clips"] == ["SOURCE_GLOSS"]


def test_avatar_generator_falls_back_to_plain_concat_when_crossfade_fails(monkeypatch) -> None:
    generator = AvatarGenerator()
    clips = [object(), object()]
    calls: list[dict[str, object]] = []

    def fail_crossfade(*args, **kwargs) -> object:
        raise RuntimeError("crossfade failed")

    def fake_concatenate(received_clips: list[object], **kwargs) -> object:
        calls.append({"clips": received_clips, **kwargs})
        return "plain-output"

    monkeypatch.setattr(generator, "_concatenate_with_crossfade", fail_crossfade)

    result = generator._concatenate_clips(
        clips,
        concatenate_videoclips=fake_concatenate,
        crossfade_seconds=0.15,
    )

    assert result == "plain-output"
    assert calls == [{"clips": clips, "method": "compose"}]
