import os
import struct
import json
import random
import string
import bisect
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
RECORD_STRUCT = struct.Struct('i100s')
RECORD_SIZE = RECORD_STRUCT.size
DATA_FILE = 'data.db'
INDEX_FILE = 'index.json'
KEY_MIN = 1
KEY_MAX = 999999
DATA_MAX_CHARS = 90
class DenseIndexDB:
    def __init__(self, data_file=DATA_FILE, index_file=INDEX_FILE):
        self.data_file = data_file
        self.index_file = index_file
        self.records = []
        self.keys = []
        self.load()
    def load(self):
        self.records = []
        if not os.path.exists(self.data_file):
            self.keys = []
            self.save_index()
            return
        with open(self.data_file, 'rb') as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            count = size // RECORD_SIZE
            f.seek(0)
            for i in range(count):
                chunk = f.read(RECORD_SIZE)
                if len(chunk) < RECORD_SIZE:
                    break
                key, raw = RECORD_STRUCT.unpack(chunk)
                data = raw.rstrip(b"\x00").decode('utf-8', errors='ignore')
                self.records.append((key, data))
        self.records.sort(key=lambda x: x[0])
        self.rebuild_index()
    def save_index(self):
        with open(self.index_file, 'w', encoding='utf-8') as f:
            json.dump(self.keys, f)
    def rebuild_index(self):
        self.keys = [k for k, _ in self.records]
        self.save_index()
    def save_all(self):
        with open(self.data_file, 'wb') as f:
            for key, data in self.records:
                b = data.encode('utf-8')[:100]
                if len(b) < 100:
                    b = b + (b'\x00' * (100 - len(b)))
                f.write(RECORD_STRUCT.pack(int(key), b))
        self.rebuild_index()
    def binary_search(self, key, visualize=False):
        a = 0
        b = len(self.keys) - 1
        comparisons = 0
        steps = []
        while a <= b:
            mid = (a + b) // 2
            comparisons += 1
            steps.append(mid)
            if self.keys[mid] == key:
                return True, mid, comparisons, steps
            if self.keys[mid] < key:
                a = mid + 1
            else:
                b = mid - 1
        return False, None, comparisons, steps
    def get_record_by_pos(self, pos):
        if pos is None: return None
        if 0 <= pos < len(self.records):
            return self.records[pos]
        return None
    def search(self, key):
        found, pos, comparisons, steps = self.binary_search(key)
        if found:
            return self.records[pos], comparisons, steps
        return None, comparisons, steps
    def add(self, key, data):
        found, pos, _, _ = self.binary_search(key)
        if found:
            return False
        bisect.insort(self.records, (int(key), data))
        self.save_all()
        return True
    def delete(self, key):
        found, pos, _, _ = self.binary_search(key)
        if not found:
            return False
        self.records.pop(pos)
        self.save_all()
        return True
    def edit(self, key, newdata):
        found, pos, _, _ = self.binary_search(key)
        if not found:
            return False
        self.records[pos] = (int(key), newdata)
        with open(self.data_file, 'r+b') as f:
            f.seek(pos * RECORD_SIZE)
            b = newdata.encode('utf-8')[:100]
            if len(b) < 100:
                b = b + (b'\x00' * (100 - len(b)))
            f.write(RECORD_STRUCT.pack(int(key), b))
        return True
    def populate_random(self, n):
        n = int(n)
        available = KEY_MAX - KEY_MIN + 1
        if n > available:
            n = available
        keys = random.sample(range(KEY_MIN, KEY_MAX + 1), n)
        recs = []
        for k in keys:
            s = ''.join(random.choices(string.ascii_letters + string.digits + ' ', k=30))
            recs.append((int(k), s))
        recs.sort(key=lambda x: x[0])
        self.records = recs
        self.save_all()
    def measure_average_comparisons(self, tries=25):
        if not self.keys:
            return 0
        tries = min(tries, len(self.keys))
        samples = random.sample(self.keys, tries)
        total = 0
        for k in samples:
            _, _, comps, _ = self.binary_search(k)
            total += comps
        return total / tries
class App:
    def __init__(self, root):
        self.root = root
        self.db = DenseIndexDB()
        self.root.title('Dense Index DB')
        self.build_ui()
        self.refresh_views()
    def build_ui(self):
        frm = ttk.Frame(self.root)
        frm.pack(fill='both', expand=True)
        left = ttk.Frame(frm)
        left.pack(side='left', fill='both', expand=True, padx=5, pady=5)
        right = ttk.Frame(frm)
        right.pack(side='right', fill='y', padx=5, pady=5)
        self.tree = ttk.Treeview(left, columns=('key','data'), show='headings', height=25)
        self.tree.heading('key', text='Key')
        self.tree.heading('data', text='Data')
        self.tree.column('key', width=80, anchor='center')
        self.tree.column('data', width=520, anchor='w')
        vsb = ttk.Scrollbar(left, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side='left', fill='both', expand=True)
        vsb.pack(side='left', fill='y')
        idx_lbl = ttk.Label(right, text='Index (keys)')
        idx_lbl.pack()
        self.index_list = tk.Listbox(right, width=20, height=20)
        self.index_list.pack()
        btn_frame = ttk.Frame(right)
        btn_frame.pack(pady=10)
        ttk.Button(btn_frame, text='Add', command=self.on_add).grid(row=0, column=0, padx=2, pady=2)
        ttk.Button(btn_frame, text='Delete', command=self.on_delete).grid(row=0, column=1, padx=2, pady=2)
        ttk.Button(btn_frame, text='Edit', command=self.on_edit).grid(row=0, column=2, padx=2, pady=2)
        ttk.Button(btn_frame, text='Search', command=self.on_search).grid(row=1, column=0, padx=2, pady=2)
        ttk.Button(btn_frame, text='Populate', command=self.on_populate).grid(row=1, column=1, padx=2, pady=2)
        ttk.Button(btn_frame, text='Measure', command=self.on_measure).grid(row=1, column=2, padx=2, pady=2)
        ttk.Button(btn_frame, text='Load CSV', command=self.on_load_csv).grid(row=2, column=0, padx=2, pady=2)
        ttk.Button(btn_frame, text='Export CSV', command=self.on_export_csv).grid(row=2, column=1, padx=2, pady=2)
        self.steps_text = tk.Text(right, height=10, width=40)
        self.steps_text.pack(pady=5)
        self.status = ttk.Label(self.root, text='')
        self.status.pack(fill='x')
    def refresh_views(self):
        self.tree.delete(*self.tree.get_children())
        for k, d in self.db.records:
            self.tree.insert('', 'end', values=(k, d))
        self.index_list.delete(0, 'end')
        for k in self.db.keys:
            self.index_list.insert('end', str(k))
        self.status.config(text=f'Records: {len(self.db.records)}')
    def on_add(self):
        key = simpledialog.askinteger('Key', f'Enter integer key ({KEY_MIN}-{KEY_MAX})', minvalue=KEY_MIN, maxvalue=KEY_MAX)
        if key is None: return
        data = simpledialog.askstring('Data', f'Enter data (1..{DATA_MAX_CHARS} chars)')
        if data is None: return
        if not data.strip():
            messagebox.showerror('Error', 'Data cannot be empty')
            return
        if len(data) > DATA_MAX_CHARS:
            messagebox.showerror('Error', f'Data too long (max {DATA_MAX_CHARS} characters)')
            return
        if len(data.encode('utf-8')) > 100:
            messagebox.showerror('Error', 'Data too long in bytes (max 100 bytes when encoded)')
            return
        ok = self.db.add(key, data)
        if not ok:
            messagebox.showerror('Error', 'Key exists')
        self.refresh_views()
    def on_delete(self):
        key = simpledialog.askinteger('Key', f'Enter integer key to delete ({KEY_MIN}-{KEY_MAX})', minvalue=KEY_MIN, maxvalue=KEY_MAX)
        if key is None: return
        ok = self.db.delete(key)
        if not ok:
            messagebox.showerror('Error', 'Key not found')
        self.refresh_views()
    def on_edit(self):
        key = simpledialog.askinteger('Key', f'Enter integer key to edit ({KEY_MIN}-{KEY_MAX})', minvalue=KEY_MIN, maxvalue=KEY_MAX)
        if key is None: return
        rec, comps, steps = self.db.search(key)
        if rec is None:
            messagebox.showerror('Error', 'Key not found')
            return
        newdata = simpledialog.askstring('Data', f'Enter new data (1..{DATA_MAX_CHARS} chars)', initialvalue=rec[1])
        if newdata is None: return
        if not newdata.strip():
            messagebox.showerror('Error', 'Data cannot be empty')
            return
        if len(newdata) > DATA_MAX_CHARS:
            messagebox.showerror('Error', f'Data too long (max {DATA_MAX_CHARS} characters)')
            return
        if len(newdata.encode('utf-8')) > 100:
            messagebox.showerror('Error', 'Data too long in bytes (max 100 bytes when encoded)')
            return
        self.db.edit(key, newdata)
        self.refresh_views()
    def animate_steps(self, steps):
        self.steps_text.delete('1.0', 'end')
        self.index_list.selection_clear(0, 'end')
        for i, mid in enumerate(steps):
            self.index_list.selection_clear(0, 'end')
            if 0 <= mid < self.index_list.size():
                self.index_list.selection_set(mid)
                self.index_list.see(mid)
            self.steps_text.insert('end', f'Step {i+1}: inspected index {mid}\n')
            self.root.update()
            self.root.after(150)
    def on_search(self):
        key = simpledialog.askinteger('Key', f'Enter integer key to search ({KEY_MIN}-{KEY_MAX})', minvalue=KEY_MIN, maxvalue=KEY_MAX)
        if key is None: return
        found, pos, comps, steps = self.db.binary_search(key)
        self.animate_steps(steps)
        if found:
            rec = self.db.get_record_by_pos(pos)
            messagebox.showinfo('Found', f'Key: {rec[0]}\nData: {rec[1]}\nComparisons: {comps}')
        else:
            messagebox.showinfo('Not found', f'Key {key} not found\nComparisons: {comps}')
    def on_populate(self):
        n = simpledialog.askinteger('Populate', 'Number of random records (max 10000)', initialvalue=1000, minvalue=1, maxvalue=10000)
        if n is None: return
        self.db.populate_random(n)
        self.refresh_views()
    def on_measure(self):
        tries = simpledialog.askinteger('Measure', 'Number of searches (20-25 suggested)', initialvalue=25, minvalue=1, maxvalue=1000)
        if tries is None: return
        avg = self.db.measure_average_comparisons(tries)
        messagebox.showinfo('Measurement', f'Average comparisons over {tries} searches: {avg:.2f}')
    def on_load_csv(self):
        path = filedialog.askopenfilename(title='Open CSV file', filetypes=[('CSV files','*.csv'), ('All files','*.*')])
        if not path:
            return
        import csv
        records = []
        try:
            with open(path, newline='', encoding='utf-8') as f:
                reader = csv.reader(f)
                first = next(reader, None)
                if first is None:
                    messagebox.showerror('Error', 'CSV is empty')
                    return
                first_is_data = False
                try:
                    int(first[0])
                    first_is_data = True
                except Exception:
                    first_is_data = False
                if first_is_data:
                    key = int(first[0])
                    data = first[1] if len(first) > 1 else ''
                    records.append((key, data))
                for row in reader:
                    if not row:
                        continue
                    try:
                        key = int(row[0])
                    except Exception:
                        messagebox.showerror('Error', f'Invalid key in CSV: {row[0]}')
                        return
                    data = row[1] if len(row) > 1 else ''
                    if not (KEY_MIN <= key <= KEY_MAX):
                        messagebox.showerror('Error', f'Key {key} out of range ({KEY_MIN}-{KEY_MAX})')
                        return
                    if not data.strip():
                        messagebox.showerror('Error', f'Empty data for key {key}')
                        return
                    if len(data) > DATA_MAX_CHARS:
                        messagebox.showerror('Error', f'Data too long for key {key} (max {DATA_MAX_CHARS} chars)')
                        return
                    if len(data.encode('utf-8')) > 100:
                        messagebox.showerror('Error', f'Data bytes too long for key {key} (max 100 bytes)')
                        return
                    records.append((key, data))
        except Exception as e:
            messagebox.showerror('Error', f'Failed to read CSV: {e}')
            return
        keys = [k for k,_ in records]
        if len(keys) != len(set(keys)):
            messagebox.showerror('Error', 'Duplicate keys found in CSV')
            return
        records.sort(key=lambda x: x[0])
        self.db.records = records
        self.db.save_all()
        self.refresh_views()
        messagebox.showinfo('Load CSV', f'Loaded {len(records)} records from CSV')
    def on_export_csv(self):
        path = filedialog.asksaveasfilename(defaultextension='.csv', filetypes=[('CSV files','*.csv')])
        if not path: return
        with open(path, 'w', encoding='utf-8') as f:
            f.write('key,data\n')
            for k, d in self.db.records:
                d2 = d.replace('"','""')
                f.write(f'{k},"{d2}"\n')
        messagebox.showinfo('Export', 'Export complete')
if __name__ == '__main__':
    root = tk.Tk()
    app = App(root)
    root.mainloop()
