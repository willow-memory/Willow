<!-- willow-addon
section: Reading more kinds of files
line: corpus-lens's process reports on your own sessions with agents, as passages: where your intent arrives, who writes the code.
source: new
added: 2026-10-31
version: 0.1.1
writes: to
network: none
role: reads
reads: .json, .md
-->
# corpus-lens

corpus-lens process reports as passages: where your intent arrives, who
writes the code.

    python adapters/stdlib/corpus-lens/corpus_lens.py \
        mirror --from FOLDER --to MIRROR

A link to a file outside FOLDER is named on stderr and left out, never read;
a link that stays inside is read as the file it comes to.

    # corpuslens report

    > This run read 21 events (dropped 0, counted not hidden)...

    ## What this run found

    - **steering_density** — 70.0% of your prompt turns arrive mid-task
    - **composition_mix** — You authored code in 0.0% of your prompts

Walks FOLDER for reports corpus-lens already wrote: markdown that starts
`# corpuslens report`, or JSON with `schema_version`, `audit` and
`results`. Each report is written to MIRROR at the same relative path with
.txt added. Session logs are not read; [agent-transcript](../agent-transcript/)
is the one that opens those.

A file that is not a report is skipped and counted. Hidden parts are not
walked.

A line over the kernel's 500 characters is broken at spaces, and a mirror over its 1 MB is written in parts, `<same path>.part2.txt` and on (each with its own map of places, where this reader keeps one), so the kernel reads all of it: it drops a bigger file whole and cuts a longer line, without a word.

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused.

**Uses:** the kernel's exit codes.

**Never:** writes inside FOLDER, opens a session log, or reads the key.
