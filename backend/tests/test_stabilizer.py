from verbaflow_api.asr.stabilizer import TranscriptStabilizer


def test_word_level_local_agreement_and_revision() -> None:
    stabilizer = TranscriptStabilizer()
    assert stabilizer.update("I need the robot").stable == ""
    result = stabilizer.update("I need the robot arm")
    assert result.stable == "I need the robot"
    assert result.provisional == "arm"
    revised = stabilizer.update("I needed a robot arm")
    assert revised.stable == "I"
    assert revised.provisional == "needed a robot arm"


def test_unicode_contractions_repeats_shortening_and_empty() -> None:
    stabilizer = TranscriptStabilizer()
    stabilizer.update("No, no está listo")
    result = stabilizer.update("No, no está listo.")
    assert result.stable == "No, no está listo"
    assert result.provisional == "."
    assert stabilizer.update("No está").stable == "No"
    assert stabilizer.update("").stable == ""


def test_reset_requires_fresh_agreement() -> None:
    stabilizer = TranscriptStabilizer()
    stabilizer.update("hello world")
    assert stabilizer.update("hello world").stable == "hello world"
    stabilizer.reset()
    assert stabilizer.update("hello world").stable == ""


def test_decomposed_unicode_keeps_original_offsets() -> None:
    stabilizer = TranscriptStabilizer()
    decomposed = "Cafe\N{COMBINING ACUTE ACCENT} listo"
    stabilizer.update(decomposed)
    result = stabilizer.update(decomposed + " ahora")
    assert result.stable == decomposed
    assert result.provisional == "ahora"
