"""Train a model that marks job titles, employers, degrees and schools.

    uv run python evaluation/train_model.py classic
    uv run python evaluation/train_model.py neural

First make the examples with prepare_training.py. A neural run is saved after every pass over the
examples. Start it again with the same settings to go on where it stopped.
"""

import argparse
import json
import pickle
import random
import time
from pathlib import Path

from cherryproof_nlp.extraction.classic import clues
from cherryproof_nlp.extraction.neural import MAX_TOKENS
from cherryproof_nlp.extraction.tagging import LABELS, Span, to_labels, visible, words

ROOT = Path(__file__).parent.parent
EXAMPLES = ROOT / "private" / "public-resumes" / "training" / "learn.jsonl"
MODELS = ROOT / ".local" / "models"
SEED = 20261224
BATCH = 16


def read_examples(limit: int | None) -> list[dict]:
    with EXAMPLES.open(encoding="utf-8") as file:
        examples = [json.loads(line) for line in file]
    random.Random(SEED).shuffle(examples)  # noqa: S311 (the same order every time)
    return examples[:limit]


def labelled(example: dict) -> tuple[list[str], list[str]]:
    places = words(example["text"])
    spans = [Span(*span) for span in example["spans"]]
    return visible(example["text"], places), to_labels(places, spans)


def train_classic(examples: list[dict], file: Path) -> None:
    from sklearn.feature_extraction import DictVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline

    seen = [clue for example in examples for clue in clues(example["text"])]
    labels = [label for example in examples for label in labelled(example)[1]]
    model = make_pipeline(DictVectorizer(), LogisticRegression(alpha=0.5, max_iter=150))
    model.fit(seen, labels)
    file.write_bytes(pickle.dumps(model))


def train_neural(examples: list[dict], start: str, folder: Path, passes: int, rate: float) -> None:
    import torch
    from transformers import AutoModelForTokenClassification, AutoTokenizer

    torch.manual_seed(SEED)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    done_file = folder / "progress.pt"
    done = torch.load(done_file, weights_only=True) if done_file.is_file() else {"passes": 0}
    source = str(folder) if done["passes"] else start
    tokenizer = AutoTokenizer.from_pretrained(source)
    model = AutoModelForTokenClassification.from_pretrained(
        source,
        id2label=dict(enumerate(LABELS)),
        label2id={label: number for number, label in enumerate(LABELS)},
    ).to(device)

    pairs = [labelled(example) for example in examples]
    steps = passes * -(-len(pairs) // BATCH)
    head = [p for name, p in model.named_parameters() if name.startswith("classifier")]
    body = [p for name, p in model.named_parameters() if not name.startswith("classifier")]
    # The last layer is new and has everything to learn, so it takes larger steps.
    optimizer = torch.optim.AdamW(
        [{"params": body, "lr": rate}, {"params": head, "lr": 10 * rate}], weight_decay=0.01
    )
    schedule = torch.optim.lr_scheduler.LambdaLR(
        optimizer, lambda step: min((step + 1) / (0.1 * steps), (steps - step) / (0.9 * steps))
    )
    if done["passes"]:
        optimizer.load_state_dict(done["optimizer"])
        schedule.load_state_dict(done["schedule"])

    for number in range(done["passes"], passes):
        model.train()
        started, total, count = time.time(), 0.0, 0
        for batch in _batches(pairs, random.Random(SEED + number)):  # noqa: S311
            encoded = tokenizer(
                [tokens for tokens, _ in batch],
                is_split_into_words=True,
                truncation=True,
                max_length=MAX_TOKENS,
                padding=True,
                return_tensors="pt",
            )
            wanted = torch.full(encoded["input_ids"].shape, -100)
            for row, (_, labels) in enumerate(batch):
                previous = None
                for token, word in enumerate(encoded.word_ids(row)):
                    if word is not None and word != previous:
                        wanted[row, token] = LABELS.index(labels[word])
                    previous = word
            loss = model(**encoded.to(device), labels=wanted.to(device)).loss
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            schedule.step()
            optimizer.zero_grad()
            total, count = total + loss.item(), count + 1
            if count % 50 == 0:
                minutes = (time.time() - started) / 60
                print(
                    f"pass {number + 1}, step {count} of {steps // passes}, "
                    f"error {total / count:.4f}, {minutes:.1f} min",
                    flush=True,
                )
        folder.mkdir(parents=True, exist_ok=True)
        model.save_pretrained(folder)
        tokenizer.save_pretrained(folder)
        torch.save(
            {
                "passes": number + 1,
                "optimizer": optimizer.state_dict(),
                "schedule": schedule.state_dict(),
            },
            done_file,
        )
        print(f"pass {number + 1} is saved, average error {total / count:.4f}", flush=True)


def _batches(pairs: list, chance: random.Random):
    """Texts of a similar length together, in a new random order for every pass."""
    order = sorted(range(len(pairs)), key=lambda i: len(pairs[i][0]) + chance.random() * 20)
    batches = [order[first : first + BATCH] for first in range(0, len(order), BATCH)]
    chance.shuffle(batches)
    for batch in batches:
        yield [pairs[i] for i in batch]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("classic", "neural"))
    parser.add_argument("--start", default=str(MODELS / "all-MiniLM-L6-v2"), help="starting model")
    parser.add_argument("--name", help="folder for the result, in .local/models")
    parser.add_argument("--passes", type=int, default=3)
    parser.add_argument("--rate", type=float, default=5e-5)
    parser.add_argument("--limit", type=int, help="use fewer examples, for a quick try")
    options = parser.parse_args()
    examples = read_examples(options.limit)
    print(f"{len(examples)} examples", flush=True)
    started = time.time()
    if options.kind == "classic":
        train_classic(examples, MODELS / f"{options.name or 'reader-classic'}.pickle")
    else:
        folder = MODELS / (options.name or "reader-small")
        train_neural(examples, options.start, folder, options.passes, options.rate)
    print(f"Ready in {(time.time() - started) / 60:.1f} minutes")


if __name__ == "__main__":
    main()
