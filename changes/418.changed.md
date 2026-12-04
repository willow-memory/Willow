index-cache keeps the manifest it last parsed for each index while its bytes are the same, so a run, or a process that lives, parses a 4 MB manifest once rather than four times.
