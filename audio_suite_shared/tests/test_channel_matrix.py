"""The documented BS.775 surround fold, measured on arrays and decoded audio.

The assertions are on the samples and levels the fold produces, never on a
value the module just computed for itself: the matrix algebra is checked against
a written six-tone 5.1 signal decoded back through a real WAV, the headroom rule
against the peak of a worst-case source, and every refusal names its reason.

Changed in 3.1.0: new file (F-M3 phase 1).
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from audio_suite_shared import channel_matrix
from audio_suite_shared.audio_conversion import numpy_to_segment, segment_to_numpy
from audio_suite_shared.exceptions import AudioConfigValueError

SR = 48_000

#: One distinct, bin-aligned tone per 5.1 channel, in FFmpeg's interleave order:
#: FL, FR, FC, LFE, BL, BR.  Distinct frequencies keep the fold's terms from
#: interfering, so each output channel's content can be measured on its own.
TONES: tuple[float, ...] = (330.0, 440.0, 550.0, 660.0, 770.0, 880.0)

AMPLITUDE = 0.2


def _five_one(*, amplitudes: tuple[float, ...] | None = None) -> np.ndarray:
    """Return a 5.1 array with one tone per channel.

    Args:
        amplitudes: Peak per channel, in channel order; all ``AMPLITUDE`` when
            omitted.

    Returns:
        A ``(6, frames)`` float64 array, one second long.
    """
    peaks = amplitudes or (AMPLITUDE,) * len(TONES)
    t = np.arange(SR) / SR
    channels = [
        peak * np.sin(2.0 * math.pi * frequency * t)
        for peak, frequency in zip(peaks, TONES)
    ]
    return np.stack(channels)


def _amplitude_at(signal: np.ndarray, frequency: float) -> float:
    """Return *signal*'s amplitude at *frequency*, in linear full scale.

    The tones are bin-aligned (a whole second, integer frequencies), so one
    DFT term is exact for them.

    Args:
        signal: One output channel, float64.
        frequency: The tone to measure.

    Returns:
        The tone's amplitude, ``0.0`` when it is absent.
    """
    frames = np.arange(signal.size)
    spectrum = np.sum(signal * np.exp(-2j * np.pi * frequency * frames / SR))
    return float(2.0 * abs(spectrum) / signal.size)


class TestTheDocumentedMatrix:
    """The coefficients, the standard and the headroom rule are one record."""

    def test_five_one_folds_the_centre_and_surrounds_at_minus_three_db(self) -> None:
        matrix = channel_matrix.downmix_matrix("5.1")

        assert matrix.channels == ("FL", "FR", "FC", "LFE", "BL", "BR")
        left = dict(zip(matrix.channels, matrix.coefficients[0]))
        right = dict(zip(matrix.channels, matrix.coefficients[1]))

        assert left["FL"] == 1.0
        assert left["FC"] == pytest.approx(math.sqrt(0.5))
        assert left["BL"] == pytest.approx(math.sqrt(0.5))
        assert left["FR"] == left["LFE"] == left["BR"] == 0.0
        assert right["FR"] == 1.0
        assert right["BR"] == pytest.approx(math.sqrt(0.5))
        assert right["FL"] == right["LFE"] == right["BL"] == 0.0

    def test_the_headroom_rule_attenuates_the_worst_case_to_full_scale(self) -> None:
        matrix = channel_matrix.downmix_matrix("5.1")

        assert matrix.worst_case_gain == pytest.approx(1.0 + 2.0 * math.sqrt(0.5))
        assert matrix.gain_db == pytest.approx(-7.65, abs=0.01)

    def test_including_the_lfe_is_explicit_and_costs_more_headroom(self) -> None:
        plain = channel_matrix.downmix_matrix("5.1")
        with_lfe = channel_matrix.downmix_matrix("5.1", include_lfe=True)

        assert with_lfe.coefficients[0][3] == pytest.approx(math.sqrt(0.5))
        assert with_lfe.gain_db < plain.gain_db
        assert "LFE included" in with_lfe.describe()

    def test_the_description_names_the_standard_the_rows_and_the_headroom(self) -> None:
        text = channel_matrix.downmix_matrix("5.1").describe()

        assert "ITU-R BS.775" in text
        assert "L = FL + 0.707 FC + 0.707 BL" in text
        assert "R = FR + 0.707 FC + 0.707 BR" in text
        assert "LFE excluded" in text
        assert f"{channel_matrix.downmix_matrix('5.1').gain_db:.2f} dB headroom" in text

    def test_the_five_zero_family_folds_with_the_same_coefficients(self) -> None:
        five_one = channel_matrix.downmix_matrix("5.1")
        five_zero = channel_matrix.downmix_matrix("5.0")
        side = channel_matrix.downmix_matrix("5.1(side)")

        assert five_zero.channels == ("FL", "FR", "FC", "BL", "BR")
        assert side.channels == ("FL", "FR", "FC", "LFE", "SL", "SR")
        assert side.coefficients == five_one.coefficients
        assert side.gain_db == five_one.gain_db
        assert "0.707 SL" in side.describe()
        five_one_left = dict(zip(five_one.channels, five_one.coefficients[0]))
        five_zero_left = dict(zip(five_zero.channels, five_zero.coefficients[0]))
        for role in ("FL", "FR", "FC", "BL"):
            assert five_zero_left[role] == five_one_left[role]

    @pytest.mark.parametrize("layout", ["quad", "7.1", "stereo", "mono", "unknown"])
    def test_a_layout_with_no_published_fold_is_refused(self, layout: str) -> None:
        with pytest.raises(AudioConfigValueError, match="No documented downmix"):
            channel_matrix.downmix_matrix(layout)

    def test_a_layout_with_an_unpublishable_role_is_refused(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A future layout must not be folded with an invented coefficient.

        ``TC`` (top centre) has no BS.1770/BS.775 fold here; the map is the
        subject, so the table is stubbed rather than a synthetic file written.
        """
        monkeypatch.setattr(
            channel_matrix, "channel_map", lambda _layout: ("FL", "FR", "TC")
        )

        with pytest.raises(AudioConfigValueError, match="TC"):
            channel_matrix.downmix_matrix("5.1")


class TestTheFoldMeasuredOnDecodedAudio:
    """A written 5.1 signal folds to what the matrix algebra says it should."""

    def test_each_output_channel_matches_the_matrix_algebra(self) -> None:
        source = _five_one()
        matrix = channel_matrix.downmix_matrix("5.1")

        folded = channel_matrix.apply_matrix(source, matrix)
        packed = numpy_to_segment(folded.audio, SR, sample_width=2, num_channels=2)
        decoded = segment_to_numpy(packed)[0].astype(np.float64)
        attenuation = 10.0 ** (matrix.gain_db / 20.0)

        for index, frequency in enumerate(TONES):
            for side, row in enumerate(matrix.coefficients):
                expected = row[index] * AMPLITUDE * attenuation
                measured = _amplitude_at(decoded[side], frequency)
                if expected == 0.0:
                    assert measured < 1e-4, (
                        f"{frequency} Hz leaked into output {side}: {measured}"
                    )
                    continue
                error_db = 20.0 * math.log10(measured / expected)
                assert abs(error_db) <= 0.1, (
                    f"{frequency} Hz in output {side}: measured {measured:.6f} "
                    f"against {expected:.6f} ({error_db:+.2f} dB)"
                )

    def test_the_worst_case_fold_does_not_clip(self) -> None:
        """All of the left output's channels at full scale still lands on it."""
        t = np.arange(SR) / SR
        tone = 0.9 * np.sin(2.0 * math.pi * 440.0 * t)
        source = np.zeros((6, SR))
        for index in (0, 2, 4):  # FL, FC and BL all fold onto the left output
            source[index] = tone

        folded = channel_matrix.apply_matrix(
            source, channel_matrix.downmix_matrix("5.1")
        )
        decoded = segment_to_numpy(
            numpy_to_segment(folded.audio, SR, sample_width=2, num_channels=2)
        )[0]

        assert folded.clipped is False
        assert float(np.max(np.abs(folded.audio))) == pytest.approx(0.9, abs=1e-6)
        assert float(np.max(np.abs(decoded))) <= 1.0

    def test_a_source_beyond_full_scale_is_clamped_and_says_so(self) -> None:
        source = np.full((6, 256), 1.5)

        folded = channel_matrix.apply_matrix(
            source, channel_matrix.downmix_matrix("5.1")
        )

        assert folded.clipped is True
        assert float(np.max(np.abs(folded.audio))) == pytest.approx(1.0)


class TestRefusals:
    """A matrix and a stream that do not describe each other are refused."""

    def test_an_array_with_the_wrong_channel_count_is_refused(self) -> None:
        matrix = channel_matrix.downmix_matrix("5.0")
        with pytest.raises(AudioConfigValueError, match="reads 5 channels"):
            channel_matrix.apply_matrix(np.zeros((6, 32)), matrix)

    def test_a_one_dimensional_array_is_refused(self) -> None:
        with pytest.raises(AudioConfigValueError, match="dimension"):
            channel_matrix.apply_matrix(
                np.zeros(32), channel_matrix.downmix_matrix("5.1")
            )

    def test_an_empty_array_is_refused(self) -> None:
        with pytest.raises(AudioConfigValueError, match="decoded empty"):
            channel_matrix.apply_matrix(
                np.zeros((6, 0)), channel_matrix.downmix_matrix("5.1")
            )

    def test_a_layout_whose_count_disagrees_with_the_array_is_refused(self) -> None:
        with pytest.raises(AudioConfigValueError, match="reads 5 channels"):
            channel_matrix.downmix_to_stereo(np.zeros((6, 32)), "5.0")
