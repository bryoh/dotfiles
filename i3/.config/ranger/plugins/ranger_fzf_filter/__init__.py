"""Adapted from MuXiu1997/ranger-fzf-filter at bf16de2e4ace415b685ff7c58306d0c5146f9f43."""

from ranger.api.commands import Command

from .filter import FzfFilter


class fzf_filter(Command):
    """Filter as you type. Enter accepts the query and Escape cancels it."""

    resolve_macros = False

    def _update(self):
        directory = self.fm.thisdir
        query = self.rest(1)
        current = directory.temporary_filter
        if not query:
            return None
        if isinstance(current, FzfFilter):
            if current.pattern != query:
                current.set_query(query)
            return current
        return FzfFilter(directory, query)

    def execute(self):
        self.fm.thisdir.filter = self._update()
        self.cancel()

    def cancel(self):
        self.fm.thisdir.temporary_filter = None
        self.fm.thisdir.refilter()

    def quick(self):
        try:
            self.fm.thisdir.temporary_filter = self._update()
            self.fm.thisdir.refilter()
        except OSError as error:
            self.fm.notify(str(error), bad=True)
            self.cancel()
        return False
