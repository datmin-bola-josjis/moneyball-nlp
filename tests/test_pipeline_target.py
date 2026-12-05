"""Tests for the `make pipeline` wiring.

`make pipeline` never ran end to end, and the reason was not only the missing
Stage C-F modules. The target chained `scrape`, whose default provider is the
Reddit OAuth path, so it died at Stage B with "missing REDDIT_CLIENT_ID" before
reaching any later stage. It also omitted `dedupe` and `metrics`, so the stages
that read `texts_deduped.parquet` and `metrics_numeric.parquet` consumed whatever
stale copy happened to be on disk, or failed on a clean clone.

These tests read the Makefile as data. They do not run the stages: running them
would scrape the network and write over `data/processed/`. What they pin is the
dependency graph, which is the part that was wrong.
"""

from __future__ import annotations

import re
from pathlib import Path

MAKEFILE = Path(__file__).resolve().parents[1] / "Makefile"


def pipeline_prerequisites() -> list[str]:
    """Prerequisites of the `pipeline` target, in the order make runs them."""
    text = MAKEFILE.read_text(encoding="utf-8")
    # A make prerequisite list can continue over lines ending in `\`; this Makefile
    # keeps it on one line, and the assert below fails loudly if that changes
    # rather than silently reading half a rule.
    match = re.search(r"^pipeline:\s*([^#\n]*?)\s*##", text, re.MULTILINE)
    assert match, "no `pipeline:` rule with a `##` help comment found in the Makefile"
    line = match.group(1)
    assert "$(PIPELINE_STAGES)" in line, (
        "`pipeline` should depend on $(PIPELINE_STAGES); a literal list made the "
        "variable easy to update and the rule easy to forget"
    )
    stages = re.search(r"^PIPELINE_STAGES\s*:?=\s*(.+)$", text, re.MULTILINE)
    assert stages, "PIPELINE_STAGES variable is missing"
    return stages.group(1).split()


def test_pipeline_does_not_chain_the_credentialled_scrape_target() -> None:
    """`scrape` needs Reddit OAuth credentials that this project does not have.

    Reddit closed self-service app creation in Nov 2025, so `make scrape` fails
    with an actionable message and a non-zero exit. A pipeline whose first
    credentialled step cannot pass is a pipeline that never reaches Stage C.
    """
    stages = pipeline_prerequisites()

    assert "scrape" not in stages, (
        "`scrape` is the OAuth path and exits before scraping; the pipeline must "
        "use the archive provider instead"
    )
    assert "scrape-arctic" in stages, "the no-credentials Reddit path must be in the pipeline"
    assert "scrape-youtube" in stages, "YouTube retrieval is a primary source, not a bonus"


def test_pipeline_runs_the_producers_before_their_consumers() -> None:
    """Every stage that reads a parquet must run after the target that writes it.

    This is the defect that survived longest: `link` reads `texts_deduped.parquet`
    and `score` reads `metrics_numeric.parquet`, but neither producer was a
    prerequisite, so a clean clone failed and a dirty workspace silently reused
    an older file.
    """
    stages = pipeline_prerequisites()

    producers = {"dedupe": "texts_deduped.parquet", "metrics": "metrics_numeric.parquet"}
    for stage, artifact in producers.items():
        assert stage in stages, f"`{stage}` writes {artifact} and must be a prerequisite"

    # Consumers, and the producer each one depends on.
    order = {name: i for i, name in enumerate(stages)}
    for consumer, producer in [("link", "dedupe"), ("score", "metrics")]:
        assert consumer in stages, f"`{consumer}` should still be part of the pipeline"
        assert order[producer] < order[consumer], (
            f"`{producer}` must run before `{consumer}`, otherwise the consumer "
            "reads a stale artifact or fails on a clean clone"
        )


def test_pipeline_covers_every_stage_target_in_order() -> None:
    """The full A-F chain, in stage order, and nothing that cannot run."""
    stages = pipeline_prerequisites()

    expected = [
        "population",
        "metrics",
        "scrape-arctic",
        "scrape-youtube",
        "dedupe",
        "link",
        "nlp",
        "score",
        "viz",
    ]
    assert stages == expected


def test_pipeline_comment_does_not_promise_a_clean_clone_run() -> None:
    """The Makefile comment must not claim the pipeline runs without setup.

    An earlier version of this comment said the pipeline "has to run from a clean
    clone ... the retrieval target that needs no credentials". That was wrong:
    `scrape-youtube` calls `youtube_client.api_key()`, which raises SystemExit
    when `YOUTUBE_API_KEY` is unset, and `population` needs cached FotMob
    payloads. A comment that promises more than the target delivers is how a
    teammate concludes the pipeline is broken rather than unconfigured.
    """
    text = MAKEFILE.read_text(encoding="utf-8")
    comment = text[text.index("# `pipeline`") : text.index("PIPELINE_STAGES :=")]

    assert "clean clone" not in comment.replace("not a clean-clone guarantee", "")
    assert "YOUTUBE_API_KEY" in comment, "the API-key requirement must be stated"
    assert "fetch-players" in comment, "the FotMob cache requirement must be stated"


def test_every_pipeline_stage_is_a_real_target() -> None:
    """A typo'd or renamed stage would pass every other test here.

    The other assertions compare the stage list against itself; none of them
    proves GNU make can resolve the names. A misspelt `scrape-artic` would make
    `make pipeline` fail with "No rule to make target" while this file stayed
    green - a test suite that certifies a broken pipeline is worse than none.
    """
    text = MAKEFILE.read_text(encoding="utf-8")
    targets = set(re.findall(r"^([a-zA-Z0-9_-]+):", text, re.MULTILINE))
    # Prerequisite names that legitimately appear but are not rules themselves.
    for stage in pipeline_prerequisites():
        assert stage in targets, f"`{stage}` is not defined as a make target"


def test_pipeline_is_serialised_against_parallel_make() -> None:
    """`make -j` would otherwise start consumers before their producers.

    `pipeline: A B C` makes A, B and C siblings: left-to-right order binds serial
    make only. Under `-j` that reintroduces exactly the stale-parquet bug this
    ordering exists to prevent, while `make -n` (serial) still looks correct.
    """
    text = MAKEFILE.read_text(encoding="utf-8")
    assert re.search(r"^\.NOTPARALLEL:\s*pipeline\s*$", text, re.MULTILINE), (
        "pipeline must be declared .NOTPARALLEL, or its stage order only holds "
        "for serial make"
    )


def test_article_target_stays_out_of_the_pipeline() -> None:
    """`scrape-articles` exits non-zero by design while the source is disabled.

    Chaining it would turn a deliberate refusal into a pipeline failure, and
    enabling the source is a team decision recorded in `docs/decisions.md`
    (AGENTS.md rule 10), not a Makefile edit.
    """
    assert "scrape-articles" not in pipeline_prerequisites()
