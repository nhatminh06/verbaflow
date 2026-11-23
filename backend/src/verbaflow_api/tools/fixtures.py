import argparse
import hashlib
import json
import shutil
import urllib.request
from pathlib import Path

from huggingface_hub import hf_hub_download

REVISION = "6e1c1eced6e68bb35b1f1d89c56478229201a2f7"
FIXTURES = {
    "english.wav": (
        "en/fleurs_en_test_3529855487992513201.wav",
        "b15246f0a22a7de701f6a6abd331edc7817ddd8795f3911af5e1c1d51cc77784",
    ),
    "spanish.wav": (
        "es/fleurs_es_419_test_4963359825952343829.wav",
        "3561bf2221222a0b3a0e3b13810c6caa2399bc1112207714d4a0003867213c2c",
    ),
}

M7_METADATA_REVISION = "c1a8c06925b8a3a32cf87973d59c7301be4a53af"
M7_NAMES = {
    "en": (
        "ami_en2001b_1993_2020",
        "fleurs_en_test_18066939864018796519",
        "fleurs_en_test_3529855487992513201",
        "fleurs_en_test_8173060820032255320",
        "librispeech_test_clean_1089_134686_0000",
        "librispeech_test_clean_1221_135767_0010",
        "librispeech_test_clean_1284_1180_0010",
        "librispeech_test_clean_260_123440_0004",
    ),
    "es": (
        "fleurs_es_419_test_10931675615482490825",
        "fleurs_es_419_test_4963359825952343829",
        "fleurs_es_419_test_5047945814639237534",
        "fleurs_es_419_test_7285658688146080595",
        "mls_es_test_10667_6706_000001",
        "mls_es_test_3471_1378_000006",
        "mls_es_test_8585_7405_000003",
    ),
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch pinned licensed evaluation audio")
    parser.add_argument("--suite", choices=("regression", "m7"), default="regression")
    args = parser.parse_args()
    if args.suite == "m7":
        fetch_m7()
        return
    destination = Path(".fixtures")
    destination.mkdir(exist_ok=True)
    for local_name, (remote_name, expected_hash) in FIXTURES.items():
        source = Path(
            hf_hub_download(
                "podscripter-project/test-fixtures",
                remote_name,
                repo_type="dataset",
                revision=REVISION,
            )
        )
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        if digest != expected_hash:
            raise RuntimeError(f"hash mismatch for {remote_name}")
        shutil.copyfile(source, destination / local_name)
    metadata = Path(__file__).with_name("fixture_manifest.json")
    shutil.copyfile(metadata, destination / "manifest.json")
    print(json.dumps({"directory": str(destination), "fixtures": sorted(FIXTURES)}))


def fetch_m7() -> None:
    destination = Path(".fixtures/m7")
    destination.mkdir(parents=True, exist_ok=True)
    fixtures = []
    for language, names in M7_NAMES.items():
        for name in names:
            metadata_url = (
                "https://raw.githubusercontent.com/algernon725/podscripter/"
                f"{M7_METADATA_REVISION}/tests/fixtures/audio/{language}/{name}.expected.json"
            )
            with urllib.request.urlopen(metadata_url, timeout=30) as response:
                metadata = json.loads(response.read())
            remote_name = metadata["audio_file"]
            source = Path(
                hf_hub_download(
                    "podscripter-project/test-fixtures",
                    remote_name,
                    repo_type="dataset",
                    revision=REVISION,
                )
            )
            local = destination / Path(remote_name).name
            shutil.copyfile(source, local)
            fixtures.append(
                {
                    "file": local.name,
                    "language": language,
                    "reference": metadata["expected_text"],
                    "duration_seconds": metadata["duration_sec"],
                    "sha256": hashlib.sha256(local.read_bytes()).hexdigest(),
                    "source": metadata["source"],
                    "license": metadata["license"],
                }
            )
    manifest = {
        "dataset": "podscripter-project/test-fixtures",
        "dataset_revision": REVISION,
        "metadata_repository": "algernon725/podscripter",
        "metadata_revision": M7_METADATA_REVISION,
        "selection": "all pinned short EN/ES single-speaker plus one EN conversation fixture",
        "fixtures": fixtures,
    }
    (destination / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({"directory": str(destination), "fixtures": len(fixtures)}))
