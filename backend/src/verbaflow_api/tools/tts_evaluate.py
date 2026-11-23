import argparse
import json
import math
import resource
import statistics
import time
from array import array

from verbaflow_api.config import Settings
from verbaflow_api.tts.piper import PiperTtsEngine

SAMPLES = {
    "en": [
        "Hello, this is a local speech test.",
        "The meeting begins at nine thirty tomorrow morning.",
        "Please close the window before you leave.",
        "I did not order the blue package.",
        "Can you tell me where the nearest station is?",
        "Our reservation is for four people under the name Rivera.",
        "The temperature dropped by twelve degrees overnight.",
        "Turn left after the bridge, then continue for two miles.",
        "Privacy matters, so this audio stays on the local computer.",
        "Although the train was delayed, everyone arrived safely.",
    ],
    "es": [
        "Hola, esta es una prueba de voz local.",
        "La reunión comienza mañana a las nueve y media.",
        "Por favor, cierra la ventana antes de salir.",
        "No pedí el paquete azul.",
        "¿Puede decirme dónde está la estación más cercana?",
        "Nuestra reserva es para cuatro personas a nombre de Rivera.",
        "La temperatura bajó doce grados durante la noche.",
        "Gira a la izquierda después del puente y sigue dos millas.",
        "La privacidad importa, así que el audio permanece en este equipo.",
        "Aunque el tren se retrasó, todos llegaron sanos y salvos.",
    ],
}


def percentile(values: list[float], fraction: float) -> float:
    return sorted(values)[math.ceil(len(values) * fraction) - 1]


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a deterministic local Piper smoke benchmark")
    parser.add_argument("--cache-dir", default=".cache/tts")
    args = parser.parse_args()
    engine = PiperTtsEngine(Settings(tts_cache_dir=args.cache_dir))
    report: dict[str, object] = {"sample_count_per_language": len(SAMPLES["en"])}
    for language, texts in SAMPLES.items():
        latencies: list[float] = []
        real_time_factors: list[float] = []
        rms_values: list[float] = []
        clipping = 0
        sample_rate = 0
        voice_id = ""
        for text in texts:
            started = time.perf_counter()
            audio = engine.synthesize(text, language)
            elapsed = time.perf_counter() - started
            samples = array("h")
            samples.frombytes(audio.pcm_s16le)
            latencies.append(elapsed * 1000)
            real_time_factors.append(elapsed / audio.duration_seconds)
            rms_values.append(math.sqrt(sum(value * value for value in samples) / len(samples)))
            clipping += sum(abs(value) >= 32767 for value in samples)
            sample_rate = audio.sample_rate
            voice_id = audio.voice_id
        report[language] = {
            "voice_id": voice_id,
            "sample_rate_hz": sample_rate,
            "latency_ms_p50": round(statistics.median(latencies), 2),
            "latency_ms_p95": round(percentile(latencies, 0.95), 2),
            "real_time_factor_p50": round(statistics.median(real_time_factors), 4),
            "real_time_factor_p95": round(percentile(real_time_factors, 0.95), 4),
            "waveform_rms_min": round(min(rms_values), 2),
            "waveform_rms_max": round(max(rms_values), 2),
            "clipped_samples": clipping,
        }
    report["peak_rss_bytes_macos"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
