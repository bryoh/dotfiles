"""Use ranger's per-directory filter interface so previews keep their own file lists."""

import os
import subprocess


class FzfFilter:
    def __init__(self, thisdir, query):
        self.thisdir = thisdir
        self.recalc_source()
        self.set_query(query)

    def recalc_source(self):
        self.files_all = self.thisdir.files_all
        self.source = b"".join(os.fsencode(item.basename) + b"\0" for item in self.files_all or [])

    def recalc_result(self):
        # Isolate the filter from interactive fzf options and preserve unusual filenames.
        result = subprocess.run(
            ["fzf", "--read0", "--print0", "--no-sort", "--filter=" + self.pattern],
            input=self.source, capture_output=True,
            env={k: v for k, v in os.environ.items() if not k.startswith("FZF_DEFAULT_")},
        )
        if result.returncode not in (0, 1):
            raise OSError(os.fsdecode(result.stderr) or "fzf failed")
        self.result = set(os.fsdecode(result.stdout).split("\0"))

    def set_query(self, query):
        self.pattern = query
        self.recalc_result()

    def search(self, name):
        if self.thisdir.files_all is not self.files_all:
            self.recalc_source()
            self.recalc_result()
        return name in self.result
