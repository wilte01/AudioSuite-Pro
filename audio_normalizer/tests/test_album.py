"""Album-mode loudness: one gain for the whole folder, applied per track.

Changed in 2.5.0: new file (PLAN_2026-11-03_2.5.0_feature_wave_1.md F-E1).

Changed in 3.2.0: the CSV takes one labelled plan per folder and writes the
``folder`` column only for a multi-album run (REC-3).

Every assertion decodes the file the tool wrote with FFmpeg and measures it.
Reading back the gain the plan holds would prove only that the plan can repeat
itself; the promises here are that each track moved by the album's gain (within
0.1 dB), that the album lands on its target (within 0.5 LU), and that the
true-peak ceiling holds on every track.

The fixtures are FLAC and 24-bit WAV: album mode writes through the same encoder
map as the per-file normalise stage (MP3, FLAC, OGG, M4A, Opus, WavPack, Speex,
plus the integer-PCM WAV/AIFF containers the shared format matrix supplies), and
the file's own bit depth survives the rewrite.

Changed in 2.6.0: album mode writes WAV/AIFF through the shared format matrix,
with the source's depth pinned, so a PCM album is no longer refused.
Changed in 2.7.0: the per-track report (F-S5) - one row per track with its
measured loudness, true peak and deviation, the CSV the run writes beside its
report, and the caveat that names a track outside the deviation window.
"""

from __future__ import annotations

import csv
import hashlib
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from pydub import AudioSegment

from audio_normalizer.core.album import (
    AlbumPlan,
    album_deviation_note,
    apply_album_gain,
    build_album_plan,
    plan_key,
    write_album_csv,
)
from audio_suite_shared import audio_probe
from audio_suite_shared.audio_formats import source_bit_depth
from audio_suite_shared.exceptions import AudioFormatError

FS = 44100
TARGET = -16.0
CEILING = -1.0


# ── Fixture builders ─────────────────────────────────────────────────────────


def _write(
    path: Path, pcm: np.ndarray, *, fmt: str = "", codec: str | None = None
) -> Path:
    """Write one mono segment as *fmt* (default: the path's own suffix).

    ``codec`` selects an integer-PCM depth for a WAV/AIFF fixture; without it the
    container's default encoder writes the samples.
    """
    raw = pcm.astype(np.int16).tobytes()
    AudioSegment(raw, frame_rate=FS, sample_width=2, channels=1).export(
        str(path),
        format=fmt or path.suffix.lstrip("."),
        parameters=["-c:a", codec] if codec else None,
    )
    return path


def _tone(
    path: Path,
    amplitude: float,
    *,
    freq: float = 440.0,
    duration_ms: int = 1200,
    codec: str | None = None,
) -> Path:
    """A steady tone: loudness tracks its amplitude, so it never hits a ceiling."""
    n = int(FS * duration_ms / 1000)
    t = np.linspace(0, duration_ms / 1000, n, endpoint=False)
    return _write(path, amplitude * np.sin(2 * np.pi * freq * t) * 32767, codec=codec)


def _peaky(path: Path, *, duration_ms: int = 1200, spike: float = 0.9) -> Path:
    """Mostly silent with full-scale spikes: low loudness, high true peak."""
    n = int(FS * duration_ms / 1000)
    pcm = np.zeros(n)
    pcm[:: FS // 8] = spike
    return _write(path, pcm * 32767)


def _lufs(path: Path) -> float:
    """Decoded integrated loudness of one file."""
    return audio_probe.measure_loudness(str(path)).integrated_lufs


def _true_peak(path: Path) -> float:
    """Decoded true peak of one file, in dBTP."""
    peak = audio_probe.measure_loudness(str(path)).true_peak_dbtp
    assert peak is not None, f"{path.name} reported no true peak"
    return peak


def _fingerprint(path: Path) -> tuple[str, int, int]:
    """SHA-256, mtime_ns and size — what an untouched file must keep."""
    stat = path.stat()
    return (
        hashlib.sha256(path.read_bytes()).hexdigest(),
        stat.st_mtime_ns,
        stat.st_size,
    )


@pytest.fixture
def uneven_album(tmp_path: Path) -> list[Path]:
    """Three tones at deliberately uneven levels, in album order."""
    return [
        _tone(tmp_path / "01 quiet.flac", 0.02),
        _tone(tmp_path / "02 medium.flac", 0.08),
        _tone(tmp_path / "03 loud.flac", 0.30),
    ]


def _plan(paths: list[Path], **overrides: float) -> AlbumPlan:
    options: dict[str, float] = {
        "target_lufs": TARGET,
        "true_peak_ceiling": CEILING,
        "tolerance": 0.5,
    }
    options.update(overrides)
    return build_album_plan([str(path) for path in paths], **options)


# ── The plan ─────────────────────────────────────────────────────────────────


class TestBuildAlbumPlan:
    """The plan's figures, checked against an independently measured reference."""

    def test_one_gain_for_the_whole_album(self, uneven_album: list[Path]) -> None:
        plan = _plan(uneven_album)

        assert set(plan.gains) == {plan_key(path) for path in uneven_album}
        assert len(set(plan.gains.values())) == 1
        assert not any(plan.limited.values())
        assert plan.gains[plan_key(uneven_album[0])] == pytest.approx(
            TARGET - plan.album_lufs, abs=1e-6
        )
        assert plan.album_true_peak is not None

    def test_the_plan_agrees_with_an_independent_single_file_reference(
        self, uneven_album: list[Path], tmp_path: Path
    ) -> None:
        """The album figure must match a concatenated reference measured as one file.

        ``measure_album_loudness`` is a concat-demuxer pass; folding the same
        tracks into one file and measuring *that* is a different decode, so the
        comparison can actually fail.
        """
        combined = AudioSegment.empty()
        for path in uneven_album:
            combined += AudioSegment.from_file(str(path))
        reference = tmp_path / "reference.flac"
        combined.export(str(reference), format="flac")

        plan = _plan(uneven_album)

        assert plan.album_lufs == pytest.approx(_lufs(reference), abs=0.1)

    def test_a_peaky_quiet_track_is_limited_and_the_rest_keep_the_album_gain(
        self, tmp_path: Path
    ) -> None:
        peaky = _peaky(tmp_path / "01 peaky.flac")
        tone = _tone(tmp_path / "02 tone.flac", 0.02)

        plan = _plan([peaky, tone])

        album_gain = TARGET - plan.album_lufs
        assert plan.limited[plan_key(peaky)] is True
        assert plan.limited[plan_key(tone)] is False
        assert plan.gains[plan_key(peaky)] == pytest.approx(
            CEILING - _true_peak(peaky), abs=0.1
        )
        assert plan.gains[plan_key(tone)] == pytest.approx(album_gain, abs=1e-6)
        assert plan.gains[plan_key(peaky)] < album_gain
        assert any("limited" in note for note in plan.notes)

    def test_an_album_already_at_target_plans_zero_gains_and_says_so(
        self, tmp_path: Path
    ) -> None:
        track = _tone(tmp_path / "track.flac", 0.1)

        plan = _plan([track], target_lufs=_lufs(track))

        assert plan.gains[plan_key(track)] == 0.0
        assert plan.limited[plan_key(track)] is False
        assert any("within" in note for note in plan.notes)

    def test_an_empty_folder_is_refused(self) -> None:
        with pytest.raises(AudioFormatError):
            build_album_plan([], target_lufs=TARGET)


# ── Applying the plan ────────────────────────────────────────────────────────


class TestApplyAlbumGain:
    """The written files, decoded and measured — never the requested gain."""

    def test_a_wav_album_moves_by_the_gain_and_keeps_its_depth(
        self, tmp_path: Path
    ) -> None:
        """A PCM album is written now, not refused, and stays at its depth."""
        tracks = [
            _tone(tmp_path / "01 quiet.wav", 0.02, codec="pcm_s24le"),
            _tone(tmp_path / "02 medium.wav", 0.08, codec="pcm_s24le"),
            _tone(tmp_path / "03 loud.wav", 0.30, codec="pcm_s24le"),
        ]
        plan = _plan(tracks)
        before = {path: _lufs(path) for path in tracks}

        for path in tracks:
            apply_album_gain(str(path), plan.gains[plan_key(path)])

        for path in tracks:
            assert _lufs(path) - before[path] == pytest.approx(
                plan.gains[plan_key(path)], abs=0.1
            )
            assert source_bit_depth(str(path)) == 24

    def test_each_track_moves_by_the_album_gain(self, uneven_album: list[Path]) -> None:
        plan = _plan(uneven_album)
        before = {path: _lufs(path) for path in uneven_album}

        applied = [
            apply_album_gain(str(path), plan.gains[plan_key(path)])
            for path in uneven_album
        ]

        assert applied == [True, True, True]
        for path in uneven_album:
            assert _lufs(path) - before[path] == pytest.approx(
                plan.gains[plan_key(path)], abs=0.1
            )

    def test_the_album_lands_on_its_target(self, uneven_album: list[Path]) -> None:
        plan = _plan(uneven_album)
        for path in uneven_album:
            apply_album_gain(str(path), plan.gains[plan_key(path)])

        measured = audio_probe.measure_album_loudness(
            [str(path) for path in uneven_album]
        ).integrated_lufs

        assert measured == pytest.approx(TARGET, abs=0.5)

    def test_the_true_peak_ceiling_holds_on_every_track(
        self, uneven_album: list[Path]
    ) -> None:
        plan = _plan(uneven_album)
        for path in uneven_album:
            key = plan_key(path)
            apply_album_gain(
                str(path),
                plan.gains[key],
                limit=plan.limited[key],
                true_peak_ceiling=CEILING,
            )

        for path in uneven_album:
            assert _true_peak(path) <= CEILING + 0.2

    def test_a_limited_track_is_held_by_the_limiter(self, tmp_path: Path) -> None:
        peaky = _peaky(tmp_path / "peaky.flac")
        tone = _tone(tmp_path / "tone.flac", 0.02)
        plan = _plan([peaky, tone])

        assert (
            apply_album_gain(
                str(peaky),
                plan.gains[plan_key(peaky)],
                limit=True,
                true_peak_ceiling=CEILING,
            )
            is True
        )

        assert _true_peak(peaky) <= CEILING + 0.2

    def test_zero_gain_writes_nothing(self, uneven_album: list[Path]) -> None:
        track = uneven_album[0]
        before = _fingerprint(track)

        assert apply_album_gain(str(track), 0.0) is False

        assert _fingerprint(track) == before

    def test_a_dry_run_writes_nothing(self, uneven_album: list[Path]) -> None:
        track = uneven_album[0]
        before = _fingerprint(track)

        assert apply_album_gain(str(track), 3.0, dry_run=True) is False

        assert _fingerprint(track) == before

    def test_tags_survive_the_gain(self, tmp_path: Path) -> None:
        from audio_suite_shared.tag_helper import read_tags_raw, write_tags_raw

        track = _tone(tmp_path / "tagged.flac", 0.05, duration_ms=600)
        write_tags_raw(str(track), {"TIT2": "Album Track"}, record_snapshot=False)

        assert apply_album_gain(str(track), -2.0) is True

        tags = read_tags_raw(str(track))
        assert any("Album Track" in str(value) for value in tags.values())

    def test_a_copy_out_gain_leaves_the_source_alone(self, tmp_path: Path) -> None:
        source = _tone(tmp_path / "source.flac", 0.05)
        destination = tmp_path / "out" / "source.flac"
        destination.parent.mkdir()
        before = _fingerprint(source)
        source_lufs = _lufs(source)

        assert apply_album_gain(str(source), -6.0, output=str(destination)) is True

        assert _fingerprint(source) == before
        assert _lufs(destination) == pytest.approx(source_lufs - 6.0, abs=0.2)


# ── Per-track report (F-S5) ───────────────────────────────────────────────────


def _measured(lufs: float, peak: float) -> SimpleNamespace:
    """Return the shape ``audio_probe.measure_loudness`` answers with."""
    return SimpleNamespace(integrated_lufs=lufs, true_peak_dbtp=peak)


def _stub_probe(
    monkeypatch: pytest.MonkeyPatch,
    album_lufs: float,
    per_track: dict[str, tuple[float, float]],
) -> None:
    """Answer the album and per-track probes from the same table."""

    def _album(paths, **_kwargs):
        return SimpleNamespace(integrated_lufs=album_lufs, true_peak_dbtp=-1.0)

    def _track(path, **_kwargs):
        lufs, peak = per_track[Path(path).name]
        return _measured(lufs, peak)

    monkeypatch.setattr(audio_probe, "measure_album_loudness", _album)
    monkeypatch.setattr(audio_probe, "measure_loudness", _track)


class TestPerTrackReport:
    """Every number the report shows comes from a measurement of that track."""

    def _plan(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> AlbumPlan:
        files = [tmp_path / "01_open.flac", tmp_path / "02_close.flac"]
        for path in files:
            path.write_bytes(b"stub")
        # The album sits 4 LU below its target, so every track moves +4 dB.  The
        # peaks stay far enough below the ceiling that neither track is limited.
        _stub_probe(
            monkeypatch,
            album_lufs=-20.0,
            per_track={
                "01_open.flac": (-21.0, -8.0),
                "02_close.flac": (-16.0, -7.0),
            },
        )
        return build_album_plan(files, target_lufs=TARGET)

    def test_the_plan_carries_one_row_per_track(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        plan = self._plan(monkeypatch, tmp_path)

        assert [row.file for row in plan.tracks] == ["01_open.flac", "02_close.flac"]
        assert [row.track_lufs for row in plan.tracks] == [-21.0, -16.0]
        assert [row.track_tp for row in plan.tracks] == [-8.0, -7.0]
        assert [row.applied_gain_db for row in plan.tracks] == [4.0, 4.0]
        assert [row.limited for row in plan.tracks] == [False, False]

    def test_the_deviation_is_measured_after_the_gain(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        plan = self._plan(monkeypatch, tmp_path)

        # -21 LUFS + 4 dB ends 1 LU under the -16 target; -16 LUFS + 4 ends 4 LU
        # over it.  The deviation is where the track ends, against the target the
        # album was measured for, not against the album's own average.
        assert [row.deviation_lu for row in plan.tracks] == [-1.0, 4.0]

    def test_a_limited_track_reports_its_own_gain_and_deviation(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        loud = tmp_path / "loud.flac"
        loud.write_bytes(b"stub")
        _stub_probe(
            monkeypatch,
            album_lufs=-20.0,
            per_track={"loud.flac": (-6.0, -0.5)},
        )

        plan = build_album_plan([loud], target_lufs=TARGET, true_peak_ceiling=-1.5)

        # The album asks for +4 dB; -0.5 dBTP plus 4 would pass the -1.5 ceiling,
        # so this track takes its own -1.0 dB instead and is named as limited.
        row = plan.tracks[0]
        assert row.limited is True
        assert row.applied_gain_db == pytest.approx(-1.0, abs=1e-6)
        assert row.deviation_lu == pytest.approx(9.0, abs=1e-6)

    def test_a_track_outside_the_window_is_named_by_the_caveat(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        plan = self._plan(monkeypatch, tmp_path)

        assert album_deviation_note(plan, 3.0) == (
            "1 of 2 tracks sits more than 3.0 LU from the album target: 02_close"
        )

    def test_a_plan_inside_the_window_records_no_caveat(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        plan = self._plan(monkeypatch, tmp_path)

        assert album_deviation_note(plan, 5.0) == ""

    def test_the_csv_carries_the_measured_row_per_track(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        plan = self._plan(monkeypatch, tmp_path)
        destination = tmp_path / "refinery_album.csv"

        written = write_album_csv({".": plan}, destination)

        assert written == destination
        with destination.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        assert list(rows[0]) == [
            "file",
            "album_lufs",
            "track_lufs",
            "track_tp",
            "applied_gain_db",
            "limited",
            "deviation_lu",
        ]
        assert [row["file"] for row in rows] == ["01_open.flac", "02_close.flac"]
        assert [row["album_lufs"] for row in rows] == ["-20.00", "-20.00"]
        assert [row["track_lufs"] for row in rows] == ["-21.00", "-16.00"]
        assert [row["track_tp"] for row in rows] == ["-8.00", "-7.00"]
        assert [row["applied_gain_db"] for row in rows] == ["4.00", "4.00"]
        assert [row["limited"] for row in rows] == ["no", "no"]
        assert [row["deviation_lu"] for row in rows] == ["-1.00", "4.00"]

    def test_a_multi_album_table_puts_the_folder_first(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        plan = self._plan(monkeypatch, tmp_path)
        destination = tmp_path / "refinery_album.csv"

        write_album_csv({"a": plan, "b": plan}, destination)

        with destination.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        assert list(rows[0])[:2] == ["folder", "file"]
        assert [row["folder"] for row in rows] == ["a", "a", "b", "b"]
