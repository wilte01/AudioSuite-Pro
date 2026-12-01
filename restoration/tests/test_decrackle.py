"""Tests for the de-crackle DSP, measured on the audio it writes.

The acceptance for F-M4 order #6 is the plan's, not a shape (``PLAN`` §4.2):

* an injected set of clicks loses **at least 90 %** of its impulses, and the
  peak residual left in 1 ms windows around them falls **at least 12 dB**;
* a control region away from the clicks changes by **less than 0.5 dB**, so the
  repair is not a gain change wearing a repair's name;
* a plain gain change on the same fixture **fails** the acceptance — the guard
  against a metric that measures loudness instead of repair;
* drum hits are **not** impulses: the detector must leave a percussive fixture
  alone, or it would sand the music down.

Every number is measured on the segment the repair returned, not on the
settings it was asked for.

Changed in 3.0.0: new de-crackle mode with rendered-audio impulse metrics
(F-M4 order #6).
"""

from __future__ import annotations

import numpy as np
import pytest
from pydub import AudioSegment

from audio_suite_shared.audio_conversion import segment_to_numpy
from audio_suite_shared.exceptions import AudioConfigurationError
from restoration.core.decrackle import (
    DEFAULT_MAX_WIDTH_MS,
    DEFAULT_RATIO,
    MAX_CONTROL_CHANGE_DB,
    MIN_IMPULSE_REDUCTION_PCT,
    MIN_RESIDUAL_DROP_DB,
    decrackle_segment,
    find_impulses,
    measure_impulse_metrics,
)

from .conftest import SR, channel, sine, to_segment

#: Where the test's clicks sit, in seconds.  Irregular spacing, so a detector
#: that only fires on a periodic grid cannot pass.
CLICK_TIMES = (
    0.031,
    0.052,
    0.087,
    0.113,
    0.146,
    0.198,
    0.241,
    0.276,
    0.318,
    0.355,
    0.402,
    0.447,
    0.489,
    0.533,
    0.571,
    0.618,
    0.664,
    0.702,
    0.749,
    0.791,
)

#: The click's amplitude, well above the tone beneath it.
CLICK_AMPLITUDE = 0.7


def clicks(mono: np.ndarray, times: tuple[float, ...] = CLICK_TIMES) -> np.ndarray:
    """Return *mono* with one-sample clicks injected at *times*.

    Args:
        mono: The signal to damage.
        times: Click positions in seconds.

    Returns:
        A copy with alternating-polarity clicks added.
    """
    cracked = mono.copy()
    for index, seconds in enumerate(times):
        position = int(round(seconds * SR))
        cracked[position] += CLICK_AMPLITUDE * (1.0 if index % 2 == 0 else -1.0)
    return cracked


def cracked_fixture() -> tuple[np.ndarray, AudioSegment]:
    """Return the fixture: the clean tone and the cracked take.

    A 1 kHz tone at ``0.05`` amplitude -- a quiet passage, where a click is
    loud enough to stand clear of the music -- with :data:`CLICK_TIMES`'
    single-sample clicks.  A single sample is the worst case for a naive
    one-pole filter and the easiest for an interpolator to rebuild, which is
    what makes the metric about the repair rather than about the click's
    width.

    Returns:
        ``(clean, cracked_segment)``.
    """
    clean = sine(0.05)
    return clean, to_segment(clicks(clean))


def drums(seconds: float = 1.0) -> np.ndarray:
    """Return a percussive fixture: decaying noise bursts every 150 ms.

    Each hit has a 2 ms attack and a 40 ms exponential decay, so it is full of
    short transients a click detector could mistake for damage -- and removing
    them would be sanding the music down.

    Args:
        seconds: Length in seconds.

    Returns:
        The waveform, mono.
    """
    rng = np.random.default_rng(11)
    total = int(SR * seconds)
    out = np.zeros(total)
    burst_length = int(SR * 0.042)
    envelope = np.exp(-np.arange(burst_length) / (0.008 * SR))
    envelope[: int(SR * 0.002)] = 1.0
    start = 0
    while start + burst_length < total:
        noise = rng.standard_normal(burst_length) * envelope
        out[start : start + burst_length] += noise * 0.5
        start += int(SR * 0.15)
    return out / float(np.max(np.abs(out)))


def decoded(segment: AudioSegment) -> np.ndarray:
    """Return the segment as float arrays shaped ``(channels, samples)``.

    Args:
        segment: Any decoded audio.

    Returns:
        The samples.
    """
    samples, _rate = segment_to_numpy(segment)
    return samples.astype(np.float64)


class TestDetection:
    """A click stands above its neighbourhood; music does not look like one."""

    def test_every_injected_click_is_found(self) -> None:
        _clean, cracked = cracked_fixture()

        positions = find_impulses(decoded(cracked), SR)

        assert len(positions) == len(CLICK_TIMES)
        expected = [int(round(seconds * SR)) for seconds in CLICK_TIMES]
        assert [start for start, _end in positions] == expected

    def test_a_clean_tone_has_no_impulse(self) -> None:
        assert find_impulses(decoded(to_segment(sine(0.15))), SR) == []

    def test_a_drum_hit_is_a_transient_not_a_click(self) -> None:
        samples = np.vstack([drums(), drums()])

        assert find_impulses(samples, SR) == []

    def test_silence_is_not_scooped(self) -> None:
        assert find_impulses(np.zeros((1, SR // 10)), SR) == []

    def test_a_burst_wider_than_the_limit_is_not_a_click(self) -> None:
        # 5 ms of noise is a scratch or a drop-out, not a click; the width
        # limit is what keeps the repair from interpolating over real audio.
        rng = np.random.default_rng(5)
        samples = np.vstack([sine(0.15), sine(0.15)])
        start = int(SR * 0.4)
        burst = rng.standard_normal(int(SR * 0.005)) * 0.5
        samples[:, start : start + burst.size] += burst

        assert find_impulses(samples, SR) == []

    def test_the_same_click_in_one_channel_only_is_still_found(self) -> None:
        left = clicks(sine(0.15))
        right = sine(0.15)

        positions = find_impulses(np.vstack([left, right]), SR)

        assert len(positions) == len(CLICK_TIMES)


class TestRepair:
    """The plan's acceptance, measured on the audio that comes back."""

    def test_the_clicks_are_removed_and_the_metrics_say_so(self) -> None:
        _clean, cracked = cracked_fixture()

        result = decrackle_segment(cracked)

        assert result.was_modified is True
        metrics = result.metrics
        assert metrics is not None
        assert metrics.impulses_before == len(CLICK_TIMES)
        assert metrics.impulses_after == 0
        assert metrics.impulse_reduction_pct >= MIN_IMPULSE_REDUCTION_PCT
        assert metrics.residual_drop_db >= MIN_RESIDUAL_DROP_DB
        assert abs(metrics.control_change_db) < MAX_CONTROL_CHANGE_DB
        assert metrics.meets_acceptance() is True

    def test_the_metrics_are_measured_on_the_returned_audio(self) -> None:
        _clean, cracked = cracked_fixture()
        positions = find_impulses(decoded(cracked), SR)

        result = decrackle_segment(cracked)
        direct = measure_impulse_metrics(
            decoded(cracked), decoded(result.audio), SR, positions
        )

        assert result.metrics is not None
        assert result.metrics.residual_after_db == pytest.approx(
            direct.residual_after_db, abs=0.05
        )
        assert result.metrics.residual_before_db == pytest.approx(
            direct.residual_before_db, abs=0.05
        )

    def test_the_residual_drop_is_the_documented_margin(self) -> None:
        # The drop is the peak's, not the window's energy: the click raises one
        # sample from 0.05 to about 0.75, a fall of roughly 20·log10(15) = 23.5 dB
        # once it is gone, while the window's total energy barely moves (the
        # tone beneath fills the millisecond).  Pinning the peak figure is what
        # keeps the metric about the click.
        _clean, cracked = cracked_fixture()

        result = decrackle_segment(cracked)

        assert result.metrics is not None
        assert result.metrics.residual_drop_db == pytest.approx(23.5, abs=1.0)
        assert result.metrics.residual_drop_db >= MIN_RESIDUAL_DROP_DB + 2.0

    def test_the_repaired_tone_keeps_its_level(self) -> None:
        clean, cracked = cracked_fixture()

        result = decrackle_segment(cracked)
        after = channel(result.audio)

        before_energy = float(np.sum(channel(cracked) ** 2))
        after_energy = float(np.sum(after**2))
        # Removing the clicks necessarily removes their own energy too, which
        # is 0.7 dB of this fixture's total; the tone itself is what must stay.
        assert abs(10 * np.log10(after_energy / before_energy)) < 1.0
        # And the samples outside the clicks are the ones that came in.
        mask = np.ones(after.size, dtype=bool)
        for seconds in CLICK_TIMES:
            position = int(round(seconds * SR))
            mask[max(0, position - 2) : position + 3] = False
        assert after[mask] == pytest.approx(channel(cracked)[mask], abs=1e-4)
        assert np.max(np.abs(after)) < 0.2

    def test_a_second_pass_finds_nothing_to_do(self) -> None:
        _clean, cracked = cracked_fixture()
        once = decrackle_segment(cracked)

        again = decrackle_segment(once.audio)

        assert again.was_modified is False
        assert again.metrics is not None
        assert again.metrics.impulses_before == 0

    def test_the_repair_reaches_every_channel(self) -> None:
        _clean, cracked = cracked_fixture()

        result = decrackle_segment(cracked)

        samples = decoded(result.audio)
        assert samples.shape[0] == 2
        for row in samples:
            assert find_impulses(row, SR) == []


class TestTheMetricRejectsABlindGainChange:
    """A -6 dB fade removes the clicks' loudness, not the clicks."""

    def test_a_gain_change_fails_the_acceptance(self) -> None:
        _clean, cracked = cracked_fixture()
        before = decoded(cracked)
        positions = find_impulses(before, SR)
        faded = before * 0.5

        metrics = measure_impulse_metrics(before, faded, SR, positions)

        assert metrics.impulses_before == metrics.impulses_after
        assert metrics.impulse_reduction_pct == 0.0
        assert metrics.residual_drop_db < MIN_RESIDUAL_DROP_DB
        assert metrics.meets_acceptance() is False


class TestCleanAudioIsReturnedUnmodified:
    """The false positive is the defect: a clean file is the same object."""

    def test_a_clean_tone_is_the_same_object(self) -> None:
        clean = to_segment(sine(0.95))

        result = decrackle_segment(clean)

        assert result.was_modified is False
        assert result.audio is clean
        assert result.metrics is not None
        assert result.metrics.impulses_before == 0

    def test_a_percussive_fixture_is_untouched(self) -> None:
        fixture = to_segment(drums())

        result = decrackle_segment(fixture)

        assert result.was_modified is False
        assert result.audio is fixture


class TestParameters:
    """Refusals at the boundary, so a bad control cannot start a run."""

    @pytest.mark.parametrize("ratio", [1.0, 0.5, -2.0])
    def test_a_ratio_at_or_below_one_raises(self, ratio: float) -> None:
        with pytest.raises(AudioConfigurationError, match="ratio"):
            decrackle_segment(to_segment(sine(0.5)), ratio=ratio)

    def test_a_zero_width_limit_raises(self) -> None:
        with pytest.raises(AudioConfigurationError, match="max_width_ms"):
            decrackle_segment(to_segment(sine(0.5)), max_width_ms=0)

    def test_the_shipped_defaults_are_the_documented_ones(self) -> None:
        assert DEFAULT_RATIO == 4.0
        assert DEFAULT_MAX_WIDTH_MS == 2.0
        assert (MIN_IMPULSE_REDUCTION_PCT, MIN_RESIDUAL_DROP_DB) == (90.0, 12.0)
        assert MAX_CONTROL_CHANGE_DB == 0.5
