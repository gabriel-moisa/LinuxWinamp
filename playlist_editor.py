"""Occurrence-aware commands shared by the table and Classic playlist."""

from functools import partial
from pathlib import Path

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtWidgets import QLineEdit

from columns import COUNTRY_TAG, search_key
from media import basic_info, metadata
from playback_order import match_selection, request_entries
from playlist_review import refresh_selected, review
from playlists import CONTROL, SCHEME, clean_title, normalize, web
from request_dialog import show_requests
from widgets import label


class PlaylistEditor:
    def requests_changed(self):
        if self.view == "Queue":
            model = self.table.model()
            if model.rowCount():
                model.dataChanged.emit(
                    model.index(0, 0), model.index(model.rowCount() - 1, model.columnCount() - 1)
                )
        if self.desk:
            self.desk.panels["playlist"].update()
        if self.jump_dialog:
            self.jump_dialog.refresh_requests()
        if self.request_dialog:
            self.request_dialog.refresh()

    def toggle_requests(self, indices):
        if self.requests.toggle(indices):
            self.requests_changed()

    def request_tracks(self, entries, titles, placement):
        """Reuse matching queue occurrences in order, appending only the shortfall."""
        if not entries:
            return
        size = len(self.queue)
        picked = []
        added_titles = {}
        for row, index in enumerate(match_selection(self.queue, entries)):
            if index is None:
                index = len(self.queue)
                if str(row) in titles:
                    added_titles[str(index)] = titles[str(row)]
                self.queue.append(entries[row][0])
            picked.append(index)
        if len(self.queue) > size:
            if added_titles:
                self.set_entry_titles("", self.entry_titles(queue=True) | added_titles)
            if not size:
                self.shuffle_order.reset()
                self.track_changed()
            self.shuffle_order.appended(size, len(self.queue) - size)
            self.refresh_background()
            self.dirty()
        selected = set(picked)
        others = [i for i in self.requests.pending if i not in selected]
        if self.requests.set_pending(others + picked if placement == "last" else picked + others):
            self.requests_changed()
        if placement == "now":
            position = self.table_position()
            self.step(1)
            self.restore_table_position(*position)
        else:
            self.show_notice(f"{self.t('Requests')} · {len(self.requests.pending)}")

    def request_menu(self, menu, indices=None):
        # Snapshot the visible order before the menu opens. A Library scan or
        # Smart View refresh may change the result positions before the click.
        title = "Request results" if indices is None else "Requests"
        submenu = menu.addMenu(self.t(title))
        if indices is None:
            indices = self.visible
        if indices:
            source = self.collection()
            entries = (
                request_entries(source, indices)
                if self.entry_key() is not None
                else [[source[i], 0, 1] for i in indices]
            )
            titles = self.copy_titles(indices)
            self.fill(
                submenu,
                [
                    (key, partial(self.request_tracks, entries, titles, placement))
                    for key, placement in (
                        ("Request first", "first"),
                        ("Request last", "last"),
                        ("Play requests now", "now"),
                    )
                ],
            )
            submenu.addSeparator()
        self.fill(submenu, [("Manage requests", partial(show_requests, self))])

    def request_click(self, event):
        return (
            event.button() == Qt.MouseButton.LeftButton
            and event.modifiers() == Qt.KeyboardModifier.AltModifier
        ) or (self.s["request_middle"] and event.button() == Qt.MouseButton.MiddleButton)

    def reveal_queue_row(self, index):
        if not 0 <= index < len(self.queue):
            return
        if not self.desk:
            if self.compact:
                self.toggle_compact()
            self.switch("Queue")
            self.focus_list(index)
            return
        panel = self.desk.panels["playlist"]
        if "playlist" not in self.s["skin_panels"]:
            self.desk.toggle("playlist")
        if panel.shaded:
            self.desk.shade("playlist")
        # A newly shown editor follows the playing row on its first paint.
        # Apply that update before scrolling to the requested occurrence.
        panel.sync()
        panel.top = max(0, min(index - panel.rows // 2, len(self.queue) - panel.rows))
        panel.select([index])
        panel.window().raise_()
        panel.window().activateWindow()
        panel.setFocus()

    def filter_entries(self, rows, query):
        indices, seconds = self.lookup.filter_rows(rows, query)
        titles = self.entry_titles()
        if not query or not titles:
            return indices, seconds
        phrase = search_key(query)
        country = COUNTRY_TAG.match(phrase)
        if country and self.lookup.stations and self.lookup.country_index(rows):
            phrase = phrase[country.end() :]
        else:
            country = None
        extra = {
            int(i)
            for i, (src, title) in titles.items()
            if phrase in search_key(title)
            and (not country or self.lookup.country_code(src) == country[1].upper())
        }
        if not extra:
            return indices, seconds
        extra.difference_update(indices)
        seconds += sum(self.lookup.durations.get(rows[i], 0) for i in extra)
        return sorted([*indices, *extra]), seconds

    def review_actions(self, *, queue=False):
        return [
            ("Review missing files", partial(review, self, "missing", queue=queue)),
            ("Review duplicates", partial(review, self, "duplicates", queue=queue)),
        ]

    def playlist_tools(self, indices, index=None, *, queue=False):
        key = self.entry_key(queue)
        items = [] if key == "" else [partial(self.request_menu, indices=indices)]
        if key is None:
            return items
        if index is None and len(indices) == 1:
            index = indices[0]
        if key == "":
            if indices:
                requested = [self.requests.number(i) for i in indices]
                title = (
                    "Remove request"
                    if all(requested)
                    else "Toggle request"
                    if any(requested)
                    else "Request"
                )
                items.append(
                    (
                        title,
                        partial(self.toggle_requests, indices),
                        "Q" if self.s["request_q"] else self.t("Alt+click"),
                    )
                )
            items.append(("Requests", partial(show_requests, self)))
            if index is not None and not queue and self.filtered():
                items.append(("Show in playlist", partial(self.reveal_queue_row, index)))
        if index is not None:
            items.append(("Edit entry", partial(self.edit_entry, index, queue=queue)))
        if indices:
            items.append(
                ("Refresh metadata", partial(refresh_selected, self, indices, queue=queue))
            )

        def sort_menu(menu):
            submenu = menu.addMenu(self.t("Sort by"))
            self.fill(
                submenu,
                [
                    (title, partial(self.sort_entries, field, queue=queue))
                    for title, field in (
                        ("Display title", "title"),
                        ("Filename", "name"),
                        ("Folder and filename", "path"),
                    )
                ],
            )

        return [*items, sort_menu, *self.review_actions(queue=queue)]

    def sort_entries(self, field, *, queue=False):
        rows = self.queue if queue else self.collection()
        editor = self.desk.panels["playlist"] if queue and self.desk else None

        def value(i):
            src = rows[i]
            if field == "title":
                info = self.lookup.get(src) or basic_info(src)
                if editor:
                    return search_key(editor.row_title(i, src, info))
                return search_key(self.entry_override(i, queue=queue) or info["title"])
            path = QUrl(src) if web(src) else None
            folder, _, name = (path.path() if path else src).rpartition("/")
            if path:
                folder = path.host() + folder
                name = name or path.host()
            if field == "name":
                return search_key(name)
            return search_key(folder), search_key(name)

        if not queue:
            self.sorted_by = None
            self.reorder_visible(sorted(self.visible, key=value), set(self.selected()))
            return
        order = sorted(range(len(rows)), key=value)
        selection = list(editor.selection) if editor and editor.valid() else []
        anchor, lead = (editor.anchor, editor.lead) if editor else (None, None)
        positions = {old: new for new, old in enumerate(order)}
        selected, current, offset = self.table_position()
        self.reorder(order, queue=True)
        if self.view == "Queue":
            selected = {positions[i] for i in selected}
            current = positions.get(current)
        self.restore_table_position(selected, current, offset)
        if editor:
            editor.sync()
            editor.select(
                sorted(positions[i] for i in selection),
                anchor=positions.get(anchor),
                lead=positions.get(lead),
            )
            if editor.lead is not None:
                editor.top = max(0, min(editor.lead - editor.rows // 2, len(rows) - editor.rows))

    def edit_entry(self, index, *, queue=False):
        rows = self.queue if queue else self.collection()
        if not 0 <= index < len(rows) or self.entry_key(queue) is None:
            return
        snapshot = rows.copy()
        old = rows[index]
        initial = self.entry_override(index, queue=queue)
        dlg, layout = self.dialog("Edit entry")
        dlg.setMinimumWidth(min(440, dlg.work_area().width() - 24))
        path, title = QLineEdit(old), QLineEdit(initial)
        title.setMaxLength(512)
        title.setPlaceholderText((self.lookup.get(old) or basic_info(old))["title"])
        title.setClearButtonEnabled(True)
        for key, field in (("Display title", title), ("Path or URL", path)):
            field.setAccessibleName(self.t(key))
            layout.addWidget(label(self.t(key)))
            layout.addWidget(field)
            if field is title:
                hint = label(self.t("Leave the title blank to use the file tags."))
                hint.setWordWrap(True)
                layout.addWidget(hint)
        if rows is self.queue and self.index == index:
            warning = label(self.t("Changing the current path stops playback."))
            warning.setWordWrap(True)
            layout.addWidget(warning)
        title.setFocus()
        title.selectAll()
        accepted = self.accept_dialog(dlg, layout)
        src, name = path.text(), clean_title(title.text())
        dlg.deleteLater()
        if not accepted or (src, name) == (old, initial):
            return
        if (
            rows is not (self.queue if queue else self.collection())
            or rows != snapshot
            or initial != self.entry_override(index, queue=queue)
        ):
            self.show_notice(self.t("List changed. Try again."))
            return
        if src != old:
            try:
                if (
                    not src.strip()
                    or CONTROL.search(src)
                    or (SCHEME.match(src) and not web(src) and not src.lower().startswith("file:"))
                ):
                    raise ValueError
                if not web(src) and not src.lower().startswith("file:"):
                    src = str(Path.home() / "Music" / Path(src).expanduser())
                src = normalize(src)
                if not web(src) and Path(src).is_dir():
                    raise ValueError
            except (ValueError, RuntimeError, OSError):
                self.error(self.t("Invalid path or URL"))
                return
        if src != old:
            if rows is self.queue and self.index == index:
                self.engine.stop()
            rows[index] = src
            if src not in self.lookup:
                self.index_entry(src, metadata(src))
        titles = self.entry_titles(queue=queue).copy()
        if name:
            titles[str(index)] = [src, name]
        else:
            titles.pop(str(index), None)
        self.set_entry_titles(self.entry_key(queue), titles)
        if rows is self.queue and self.index == index and src != old:
            self.track_changed()
        self.refresh_background()
        if rows is self.queue and self.desk:
            self.desk.panels["playlist"].select([index])
        self.dirty()
