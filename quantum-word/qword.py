"""Learn a tiny next-word distribution and sample it with two Qiskit qubits."""

import argparse
import json
import math
import webbrowser
from collections import Counter
from pathlib import Path

from qiskit import QuantumCircuit
from qiskit.circuit.library import RYGate
from qiskit.primitives import StatevectorSampler
from qiskit.transpiler import generate_preset_pass_manager

WORDS = ("آرام", "روشن", "تاریک", "زیبا")
# Repeated phrase endings in the demonstration's miniature training corpus.
CORPUS = {
    "امشب آسمان": "تاریک تاریک تاریک تاریک تاریک تاریک روشن زیبا",
    "امروز هوا": "روشن روشن روشن روشن زیبا زیبا زیبا آرام",
    "این دریا": "آرام آرام آرام آرام آرام آرام زیبا زیبا",
    "این منظره": "زیبا زیبا زیبا زیبا زیبا زیبا روشن آرام",
}


def fit():
    model = {}
    for context, endings in CORPUS.items():
        counts = Counter(endings.split())
        total = counts.total() + len(WORDS)
        model[context] = [(counts[word] + 1) / total for word in WORDS]
    return model


def rotation(probability_of_one):
    return 2 * math.asin(math.sqrt(probability_of_one))


def word_circuit(probabilities):
    p00, p01, p10, p11 = probabilities
    low, high = p00 + p01, p10 + p11
    circuit = QuantumCircuit(2)
    circuit.ry(rotation(high), 1)
    circuit.append(RYGate(rotation(p01 / low)).control(ctrl_state=0), [1, 0])
    circuit.append(RYGate(rotation(p11 / high)).control(), [1, 0])
    circuit.measure_all()
    return circuit


def run(shots, seed, device):
    model = fit()
    circuits = [word_circuit(probs) for probs in model.values()]
    simulated = StatevectorSampler(seed=seed).run(circuits, shots=shots).result()
    hardware = None
    backend_name = job_id = None

    if device:
        from qiskit_ibm_runtime import QiskitRuntimeService
        from qiskit_ibm_runtime.executor_sampler import Sampler

        service = QiskitRuntimeService()
        if device == "auto":
            backend = service.least_busy(operational=True, simulator=False, min_num_qubits=2)
        else:
            backend = service.backend(device)
        backend_name = backend.name
        compiler = generate_preset_pass_manager(backend=backend, optimization_level=2,
                                                seed_transpiler=seed)
        job = Sampler(mode=backend).run(compiler.run(circuits), shots=shots)
        job_id = job.job_id()
        print(f"IBM job: {job_id}", flush=True)
        hardware = job.result()

    rows = []
    for index, (context, probabilities) in enumerate(model.items()):
        row = {"context": context, "target": probabilities,
               "local": read_counts(simulated[index]),
               "circuit": str(circuits[index].draw(output="text", fold=-1))}
        if hardware is not None:
            row["hardware"] = read_counts(hardware[index])
        rows.append(row)
    return {"words": WORDS, "rows": rows, "backend": backend_name, "job": job_id,
            "shots": shots, "seed": seed}


def read_counts(result):
    counts = result.data.meas.get_int_counts()
    return [counts.get(index, 0) for index in range(len(WORDS))]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shots", type=int, default=2048)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--ibm", nargs="?", const="auto", metavar="BACKEND",
                        help="Submit one job using a saved IBM Quantum account.")
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("demo.html"))
    parser.add_argument("--open", action="store_true", help="Open the generated report.")
    args = parser.parse_args()
    if args.shots < 1 or args.seed < 0:
        parser.error("--shots must be positive and --seed must be non-negative")
    report = run(args.shots, args.seed, args.ibm)
    template = Path(__file__).with_name("report.html").read_text(encoding="utf-8")
    payload = json.dumps(report, ensure_ascii=True).replace("<", "\\u003c")
    args.output.write_text(template.replace("REPORT_DATA", payload), encoding="utf-8")
    print(args.output.resolve())
    if args.open:
        webbrowser.open(args.output.resolve().as_uri())


if __name__ == "__main__":
    main()
