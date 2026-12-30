"""The window of the inventory. The data and its rules are in store.py."""

import pathlib
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import store as data

COLUMNS = (("code", "Code", 110), ("name", "Name", 230), ("kind", "Kind", 100), ("quantity", "Quantity", 90), ("note", "Note", 260))


class Window(ttk.Frame):
    def __init__(self, root, store, ask=messagebox.askyesno):
        super().__init__(root, padding=16)
        self.root, self.store, self.ask = root, store, ask
        root.title("Game inventory")
        root.minsize(640, 460)
        self.pack(fill="both", expand=True)
        style = ttk.Style(root)
        style.configure("Treeview", rowheight=28, font=("Segoe UI", 11))
        style.configure("Treeview.Heading", font=("Segoe UI Semibold", 10))
        style.configure("Bad.TLabel", foreground="#a8321f")
        self.words, self.kind, self.sort = tk.StringVar(), tk.StringVar(value="All kinds"), ("name", False)

        top = ttk.Frame(self)
        top.pack(fill="x")
        ttk.Label(top, text="Search", underline=0).pack(side="left")
        self.search = ttk.Entry(top, textvariable=self.words, width=28)
        self.search.pack(side="left", padx=(6, 10))
        box = ttk.Combobox(top, textvariable=self.kind, values=("All kinds", *data.KINDS), state="readonly", width=12)
        box.pack(side="left")
        ttk.Button(top, text="Export CSV", command=self.export).pack(side="right")
        self.words.trace_add("write", lambda *_: self.show())
        self.kind.trace_add("write", lambda *_: self.show())

        self.message = ttk.Label(self)
        self.message.pack(side="bottom", fill="x", pady=(10, 0))
        form = ttk.LabelFrame(self, text="Item", padding=10)
        form.pack(side="bottom", fill="x", pady=(12, 0))
        self.fields = {name: tk.StringVar() for name, *_ in COLUMNS}
        self.inputs = {}
        for i, (name, title, _) in enumerate(COLUMNS):
            ttk.Label(form, text=title).grid(row=0, column=i, sticky="w", padx=3)
            if name == "kind":
                put = ttk.Combobox(form, textvariable=self.fields[name], values=data.KINDS, state="readonly", width=10)
            elif name == "quantity":
                put = ttk.Spinbox(form, textvariable=self.fields[name], from_=0, to=data.MOST, width=8)
            else:
                put = ttk.Entry(form, textvariable=self.fields[name], width={"code": 11, "name": 22, "note": 26}[name])
            put.grid(row=1, column=i, sticky="ew", padx=3)
            self.inputs[name] = put
        form.columnconfigure((1, 4), weight=1)
        row = ttk.Frame(form)
        row.grid(row=2, column=0, columnspan=5, sticky="w", pady=(10, 0))
        self.save = ttk.Button(row, text="Add", command=self.store_item)
        self.buttons = {"New": ttk.Button(row, text="New", command=self.clear), "Delete": ttk.Button(row, text="Delete", command=self.delete), "-1": ttk.Button(row, text="Use one", command=lambda: self.step(-1)), "+1": ttk.Button(row, text="Get one", command=lambda: self.step(1))}
        for button in (self.save, *self.buttons.values()):
            button.pack(side="left", padx=(0, 6))

        table = ttk.Frame(self)
        table.pack(fill="both", expand=True, pady=(12, 0))
        self.table = ttk.Treeview(table, columns=[c[0] for c in COLUMNS], show="headings", selectmode="browse")
        for name, title, width in COLUMNS:
            self.table.heading(name, text=title, command=lambda n=name: self.order(n))
            self.table.column(name, width=width, minwidth=60, anchor="e" if name == "quantity" else "w", stretch=name in ("name", "note"))
        bar = ttk.Scrollbar(table, command=self.table.yview)
        self.table.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.table.pack(fill="both", expand=True)
        self.empty = ttk.Label(self.table, anchor="center")
        self.table.bind("<<TreeviewSelect>>", lambda _: self.pick())
        for keys, action in (("<Control-n>", self.clear), ("<Control-f>", self.search.focus_set), ("<Control-s>", self.store_item), ("<Control-e>", self.export)):
            root.bind(keys, lambda _, a=action: (a(), "break")[1])
        self.table.bind("<Delete>", lambda _: self.delete())
        for put in self.inputs.values():
            put.bind("<Return>", lambda _: self.store_item())
        self.chosen = self.seen = None
        self.clear()
        self.show()

    def say(self, words, bad=False):
        self.message.configure(text=words, style="Bad.TLabel" if bad else "TLabel")

    def try_(self, action, done):
        """Every fault is shown in the window. Nothing fails silently. `result` is what the action gave back."""
        try:
            self.result = action()
        except (data.Fault, OSError, data.sqlite3.Error) as error:
            if isinstance(error, data.Fault):
                self.show()  # another window may have changed what the table shows
            self.say(str(error), True)
            return False
        self.show()
        self.say(done)
        return True

    def rows(self):
        rows = self.store.search(self.words.get(), "" if self.kind.get() == "All kinds" else self.kind.get())
        name, down = self.sort
        return sorted(rows, key=lambda r: r[name] if name == "quantity" else r[name].casefold(), reverse=down)

    def order(self, name):
        self.sort = (name, self.sort[0] == name and not self.sort[1])
        self.show()

    def show(self):
        rows, keep = self.rows(), self.chosen
        self.table.delete(*self.table.get_children())
        for row in rows:
            self.table.insert("", "end", iid=row["code"], values=[row[c[0]] for c in COLUMNS])
        if keep and self.table.exists(keep):
            self.table.selection_set(keep)
        if rows:
            self.empty.place_forget()
        else:
            self.empty.configure(text="Nothing fits this search." if self.store.search() else "No items yet. Fill in the fields below and choose Add.")
            self.empty.place(relx=0.5, rely=0.5, anchor="center")
        self.say(f"{len(rows)} items, {sum(r['quantity'] for r in rows)} pieces")

    def pick(self):
        chosen = self.table.selection()
        if chosen and chosen[0] != self.chosen:  # the same one again is only a new order of the table: keep what is typed
            self.load(chosen[0])

    def load(self, code):
        """Put an item into the fields. `seen` is what they began with."""
        item = self.store.get(code)
        if not item:
            return self.clear()
        self.chosen, self.seen = item["code"], dict(item)
        for name, field in self.fields.items():
            field.set(item[name])
        self.inputs["code"].configure(state="disabled")
        self.save.configure(text="Save")
        for name in ("Delete", "-1", "+1"):
            self.buttons[name].configure(state="normal")

    def clear(self):
        self.chosen = self.seen = None
        self.table.selection_remove(*self.table.selection())
        for name, field in self.fields.items():
            field.set({"kind": data.KINDS[0], "quantity": "1"}.get(name, ""))
        self.inputs["code"].configure(state="normal")
        self.save.configure(text="Add")
        for name in ("Delete", "-1", "+1"):
            self.buttons[name].configure(state="disabled")
        self.inputs["code"].focus_set()

    def store_item(self):
        values = {name: field.get() for name, field in self.fields.items()}
        if self.chosen:
            code, mine = self.chosen, {name: values[name] for name in ("name", "kind", "quantity", "note")}
            now, more = self.store.get(code) or self.seen, ""
            mine, taken, both = data.merge(self.seen, mine, now)  # another window may have changed the item since it was chosen
            if both and not self.ask("Changed in another window", "\n".join(f"{name.capitalize()} is now “{now[name]}” there. You wrote “{mine[name]}”." for name in both) + "\n\nSave yours over it?", parent=self.root):
                return self.say("Nothing was saved. Your text is still here.", True)
            if taken:
                more = f" The {' and the '.join(taken)} came from another window."
            if self.try_(lambda: self.store.edit(code, *mine.values(), now), f"{code} was saved.{more}"):
                self.load(code)
        elif self.try_(lambda: self.store.add(*(values[n] for n in ("code", "name", "kind", "quantity", "note"))), f"{values['code'].strip().upper()} was added."):
            self.clear()

    def step(self, change):
        if self.chosen and self.fields["quantity"].get().strip() != str(self.seen["quantity"]):
            return self.say("The quantity you typed is not saved yet. Save it first.", True)
        if self.chosen and self.try_(lambda: self.store.move({self.chosen: change}), "One more." if change > 0 else "One used."):
            self.seen["quantity"] = self.result[self.chosen]
            self.fields["quantity"].set(self.seen["quantity"])

    def delete(self):
        if not self.chosen:
            return
        item = self.store.get(self.chosen) or self.seen
        if self.ask("Delete", f"Delete {item['name']} ({item['quantity']})?", parent=self.root) and self.try_(lambda: self.store.delete(self.chosen), f"{item['name']} was deleted."):
            words = self.message.cget("text")
            self.clear()
            self.say(words)

    def export(self, path=None):
        path = path or filedialog.asksaveasfilename(parent=self.root, defaultextension=".csv", filetypes=[("CSV", "*.csv")], initialfile="inventory.csv")
        if path:
            rows = self.rows()
            self.try_(lambda: self.store.export(path, rows), f"{len(rows)} items were saved to {path}")


def main():
    place = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).with_name("inventory.db")
    root, new = tk.Tk(), not place.exists()
    try:
        store = data.Store(place)
    except data.Fault as error:
        root.withdraw()
        messagebox.showerror("Game inventory", str(error))
        return
    if new:
        data.fill(store)
    Window(root, store)
    root.mainloop()
    store.close()


if __name__ == "__main__":
    main()
