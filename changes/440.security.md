`kart`: a job over your folder no longer sees what the box never reads. The
folder was mounted whole, so a job could read the `.env`, `.git` config and
private dot-folders beside your notes (Kartikeya's scan flags `cat .env` by
name only; a `find -name ".*" -exec cat` got through). Every entry with a
name starting with a dot, at any depth, is now not there, as in the kernel's
walk; a folder that needs more than 256 mounts to leave them out is refused,
never mounted whole
