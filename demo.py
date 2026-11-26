"""Диспетчер ТЗ. Запуск: python demo.py (Python 3.10+ с Tk)."""
import math
import statistics
from dataclasses import dataclass, replace
import tkinter as tk
from tkinter import ttk, messagebox


@dataclass
class Job:
    id: int
    created: float
    sp: int
    analyst: str
    duration: float
    due: float
    preferred: int
    developer: int = -1
    assigned: float = math.inf
    started: float = math.inf
    done: float = math.inf


def arrivals(devs, rate, days, bias, seed):
    def random():
        nonlocal seed
        seed = (seed * 1664525 + 1013904223) & 0xffffffff
        return (seed + 1) / 4294967297

    jobs = []
    time = 0
    if rate == 0:
        return jobs
    while True:
        time -= math.log(random()) / rate
        if time >= days:
            return jobs
        sp = (1, 2, 3, 5, 8)[int(random() * 5)]
        analyst = ('Анна', 'Илья', 'Мария')[int(random() * 3)]
        duration = sp * (.22 + .16 * random())
        due = time + sp * .36 + random() * 2 + 1
        roll, developer = random(), int(random() * devs)
        jobs.append(Job(len(jobs) + 1, time, sp, analyst, duration, due,
                        0 if roll * 100 < bias else developer))


def simulate(source, devs, cap, balanced):
    jobs = [replace(job) for job in source]
    teams = [[] for _ in range(devs)]
    pending = []
    index = 0
    while index < len(jobs) or pending:
        incoming = jobs[index].created if index < len(jobs) else math.inf
        completion = min((team[0].done for team in teams if team), default=math.inf)
        time = min(incoming, completion)
        for team in teams:
            if team and team[0].done <= time:
                team.pop(0)
        while index < len(jobs) and jobs[index].created <= time:
            pending.append(jobs[index])
            index += 1
        waiting = []
        for job in pending:
            candidates = range(devs) if balanced else (job.preferred,)
            free = [i for i in candidates if len(teams[i]) < cap]
            if not free:
                waiting.append(job)
                continue
            developer = min(free, key=lambda i: teams[i][-1].done if teams[i] else time)
            team = teams[developer]
            job.developer = developer
            job.assigned = time
            job.started = team[-1].done if team else time
            job.done = job.started + job.duration
            team.append(job)
        pending = waiting
    return jobs


def metrics(jobs, devs, days):
    waits = sorted(job.assigned - job.created for job in jobs)
    deviations = []
    for day in range(1, days + 1):
        counts = [0] * devs
        for job in jobs:
            if job.assigned <= day < job.done:
                counts[job.developer] += 1
        deviations.append(statistics.pstdev(counts))
    n = len(jobs)
    return (statistics.mean(waits) if n else None,
            waits[math.ceil(.9 * n) - 1] if n else None,
            100 * sum(w <= 1 for w in waits) / n if n else None,
            statistics.mean(deviations),
            100 * sum(j.done <= j.due for j in jobs) / n if n else None,
            sum(j.done <= days for j in jobs))


def fluid(c, mu, peak):
    points = [2.]
    for step in range(80):
        x = points[-1]
        rate = peak if 20 <= step < 40 else 2
        points.append(x + .25 * (rate - mu * min(x, c)))
    return points


def number(value):
    return '—' if value is None else f'{value:.2f}'.rstrip('0').rstrip('.').replace('.', ',')


class Stand:
    def __init__(self, root):
        self.root = root
        self.timer = None
        root.title('Диспетчер ТЗ')
        root.geometry('1220x840')
        root.minsize(850, 650)
        root.configure(bg='#eef2f9')
        style = ttk.Style(root)
        style.theme_use('clam')
        style.configure('.', font=('Segoe UI', 10), background='#eef2f9', foreground='#172740')
        style.configure('Treeview', rowheight=25, fieldbackground='white', background='white')
        style.configure('Treeview.Heading', font=('Segoe UI', 10, 'bold'))
        style.configure('TNotebook.Tab', padding=(16, 8))
        header = tk.Frame(root, bg='#142039', padx=24, pady=14)
        header.pack(fill='x')
        tk.Label(header, text='Диспетчер ТЗ', bg='#142039', fg='white',
                 font=('Segoe UI', 23, 'bold')).pack(anchor='w')
        tk.Label(header, text='Имитационный стенд  /  Время в рабочих днях',
                 bg='#142039', fg='#a8c8fa').pack(anchor='w')
        tabs = ttk.Notebook(root)
        tabs.pack(fill='both', expand=True, padx=16, pady=12)
        self.des, self.flow, notes = [ttk.Frame(tabs, padding=10) for _ in range(3)]
        for frame, title in zip((self.des, self.flow, notes),
                                ('Распределение', 'Мощность команды', 'Разбор модели')):
            tabs.add(frame, text=title)
        tabs.bind('<<NotebookTabChanged>>', lambda _: self.pause())
        self.params = self.form(self.des, (
            ('Разработчики', 5, 2, 12), ('ТЗ в день', 4., 0, 25),
            ('Рабочие дни', 20, 1, 120), ('Лимит ТЗ', 2, 1, 8),
            ('Перекос, %', 70, 0, 100), ('Число генератора', 42, 1, 2147483647)), self.run)
        self.kpis = ttk.Label(self.des, font=('Segoe UI', 11, 'bold'), padding=(0, 10))
        self.kpis.pack(fill='x')
        charts = ttk.Panedwindow(self.des, orient='horizontal')
        charts.pack(fill='x')
        left, right = ttk.Frame(charts), ttk.Frame(charts)
        charts.add(left, weight=3)
        charts.add(right, weight=2)
        ttk.Label(left, text='Без исполнителя · балансировка / база').pack(anchor='w')
        self.queue_chart = self.canvas(left, 180, self.plot_queues)
        ttk.Label(right, text='Назначенные ТЗ и загрузка команды').pack(anchor='w')
        self.team = self.table(right, ('Исполнитель', 'L / лимит', 'R', 'ТЗ · аналитик'),
                               (105, 60, 54, 245), 6)
        controls = ttk.Frame(self.des, padding=(0, 8))
        controls.pack(fill='x')
        self.scenario = self.choice(controls, ('Балансировка', 'База'), 15)
        self.status = self.choice(controls, ('Все статусы', 'Без исполнителя', 'У исполнителя', 'В работе', 'Готово'), 17)
        self.play = ttk.Button(controls, text='Воспроизвести', command=self.toggle)
        self.play.pack(side='left', padx=6)
        self.day = ttk.Label(controls, width=12)
        self.day.pack(side='left')
        self.slider = tk.Scale(controls, resolution=.25, showvalue=False, orient='horizontal',
                               command=lambda _: self.board(), bg='#eef2f9', highlightthickness=0)
        self.slider.pack(side='left', fill='x', expand=True)
        self.log = self.table(self.des, ('ТЗ', 'Аналитик', 'Исполнитель', 'Статус', 'SP',
                                         'Создано', 'Назначено', 'Начато', 'Готово', 'Дедлайн'),
                              (55, 70, 106, 116, 34, 64, 70, 64, 64, 65), 8)
        self.flow_params = self.form(self.flow, (
            ('Разработчики', 5, 1, 30), ('Завершений на человека в день', .5, .1, 4),
            ('Поток в пике', 4., 0, 30)), self.run_flow)
        self.flow_result = ttk.Label(self.flow, padding=(0, 14))
        self.flow_result.pack(anchor='w')
        self.flow_chart = self.canvas(self.flow, 330, self.plot_flow)
        ttk.Label(self.flow, text='Синий — накопление, терракотовый — граница насыщения. '
                  'Пик в дни 5–10, шаг 0,25 дня.').pack(anchor='w')
        explanation = tk.Text(notes, wrap='word', padx=18, pady=16, font=('Segoe UI', 12),
                              foreground='#172740', background='white', relief='flat')
        explanation.pack(fill='both', expand=True)
        explanation.insert('end', (
            'Что показывает эксперимент\n\n'
            'База привязывает часть ТЗ к первому разработчику. Если его лимит исчерпан, '
            'задача ждёт. Балансировка учитывает остаток работы у доступных исполнителей. '
            'При любом правиле каждый исполнитель одновременно выполняет одно ТЗ. '
            'Лимит включает выполняемое ТЗ и личную очередь.\n\n'
            'KPI сравниваются на одной синтетической когорте. Для ожидания и дедлайнов '
            'симуляция завершает все задачи после прекращения поступлений. Объём завершений '
            'и средний разброс загрузки по концам дней считаются внутри горизонта. '
            'Дедлайн отсчитывается от создания, поэтому ожидание входит в срок.\n\n'
            'Потоковая модель описывает совокупную нагрузку. Индивидуальные сроки и '
            'эффект политики назначения рассчитываются в дискретно-событийной модели.\n\n'
            'Результат зависит от предположений о базовом процессе. Для команды нужны '
            'исторические логи и проверка на отдельном периоде. Для оценки качества нужны '
            'дефекты, возвраты и повторные открытия. Доска показывает ход симуляции.'
        ))
        explanation.configure(state='disabled')
        self.run()
        self.run_flow()

    def form(self, parent, specs, submit):
        bar = ttk.Frame(parent)
        bar.pack(fill='x')
        fields = []
        for col, (name, value, low, high) in enumerate(specs):
            ttk.Label(bar, text=name).grid(row=0, column=col, sticky='w', padx=4)
            entry = ttk.Entry(bar, width=13)
            entry.insert(0, str(value))
            entry.grid(row=1, column=col, sticky='w', padx=4, pady=5)
            entry.bind('<Return>', lambda _: submit())
            fields.append((name, entry, type(value), low, high))
        ttk.Button(bar, text='Пересчитать', command=submit).grid(row=1, column=len(specs), padx=8)
        return fields

    def read(self, fields):
        result = []
        for name, entry, convert, low, high in fields:
            try:
                value = convert(entry.get().replace(',', '.'))
                if low <= value <= high:
                    result.append(value)
                    continue
            except ValueError:
                pass
            messagebox.showerror('Проверьте параметры', f'{name} — от {low} до {high}')
            return None
        return result

    def table(self, parent, columns, widths, height):
        frame = ttk.Frame(parent)
        frame.pack(fill='both', expand=True)
        tree = ttk.Treeview(frame, columns=columns, show='headings', height=height)
        scroll = ttk.Scrollbar(frame, command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        tree.pack(side='left', fill='both', expand=True)
        for name, width in zip(columns, widths):
            tree.heading(name, text=name)
            tree.column(name, width=width, minwidth=30)
        tree.tag_configure('stripe', background='#edf3fc')
        return tree

    def choice(self, parent, items, width):
        box = ttk.Combobox(parent, values=items, width=width, state='readonly')
        box.current(0)
        box.pack(side='left', padx=(0, 5))
        box.bind('<<ComboboxSelected>>', lambda _: self.board())
        return box

    def canvas(self, parent, height, redraw):
        canvas = tk.Canvas(parent, height=height, bg='white', highlightthickness=0)
        canvas.pack(fill='x')
        canvas.bind('<Configure>', lambda _: redraw())
        return canvas

    def run(self):
        args = self.read(self.params)
        if args is None:
            return
        self.pause()
        self.devs, rate, self.days, self.cap, bias, seed = args
        source = arrivals(self.devs, rate, self.days, bias, seed)
        self.jobs = [simulate(source, self.devs, self.cap, mode) for mode in (True, False)]
        scores = [metrics(jobs, self.devs, self.days) for jobs in self.jobs]
        names = ('Ожидание, дн.', 'P90, дн.', 'За ≤1 день, %', 'σL, ТЗ', 'В срок, %', 'Завершено')
        self.kpis.configure(text='Балансировка / база\n' + '     |     '.join(
            f'{name}  {number(a)} / {number(b)}' for name, a, b in zip(names, *scores)))
        self.queues = [[sum(j.created <= i/4 < j.assigned for j in jobs)
                        for i in range(self.days * 4 + 1)] for jobs in self.jobs]
        self.slider.configure(to=self.days)
        self.slider.set(min(self.days, 10))
        self.plot_queues()
        self.board()

    def run_flow(self):
        args = self.read(self.flow_params)
        if args is None:
            return
        c, mu, peak = args
        data = fluid(c, mu, peak)
        self.flow_series = [data, [c] * len(data)]
        self.flow_result.configure(text=f'Максимум: {number(max(data))} ТЗ     ·     '
                                   f'Остаток: {number(data[-1])} ТЗ     ·     '
                                   f'Очередь в пике: {number(max(0, max(data)-c))} ТЗ     ·     '
                                   f'Мощность: {number(c*mu)} ТЗ/день')
        self.plot_flow()

    def plot_queues(self):
        self.plot(self.queue_chart, self.queues, self.days)

    def plot_flow(self):
        self.plot(self.flow_chart, self.flow_series, 20)

    def plot(self, canvas, series, days):
        canvas.delete('all')
        width, height = canvas.winfo_width(), canvas.winfo_height()
        if width < 60 or height < 60:
            return
        left, right, bottom, top = 42, width - 20, height - 26, 12
        maximum = max(1, *(max(line) for line in series))
        for i in range(5):
            x = left + (right - left) * i / 4
            y = bottom - (bottom - top) * i / 4
            canvas.create_line(left, y, right, y, fill='#e0e8f5')
            canvas.create_text(left - 7, y, text=number(maximum * i/4), anchor='e')
            canvas.create_text(x, bottom + 12, text=number(days * i/4))
        for line, color in zip(series, ('#2055ca', '#b95135')):
            coords = [(left + (right-left)*i/(len(line)-1), bottom - (bottom-top)*v/maximum)
                      for i, v in enumerate(line)]
            canvas.create_line(*coords, fill=color, width=2)

    def board(self):
        t = self.slider.get()
        self.day.configure(text=f'День {number(t)}')
        jobs = self.jobs[self.scenario.current()]
        arrived = [j for j in jobs if j.created <= t]
        self.team.delete(*self.team.get_children())
        for i in range(self.devs):
            own = [j for j in arrived if j.developer == i and j.assigned <= t < j.done]
            tasks = ' / '.join(f'ТЗ-{j.id} · {j.analyst}' + (' (очередь)' if t < j.started else '') for j in own)
            self.team.insert('', 'end', values=(f'Разработчик {i+1}', f'{len(own)} / {self.cap}',
                                                number(len(own)/self.cap), tasks or 'Свободен'))
        self.log.delete(*self.log.get_children())
        for j in reversed(arrived):
            state = ('Без исполнителя' if t < j.assigned else 'У исполнителя' if t < j.started
                     else 'В работе' if t < j.done else 'Готово')
            if self.status.current() and self.status.get() != state:
                continue
            observed = [number(value) if value <= t else '—' for value in (j.assigned, j.started, j.done)]
            self.log.insert('', 'end', values=(f'ТЗ-{j.id}', j.analyst,
                f'Разработчик {j.developer+1}' if j.assigned <= t else '—', state, j.sp,
                number(j.created), *observed, number(j.due)), tags=('stripe',) if j.id % 2 else ())

    def pause(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
        self.play.configure(text='Воспроизвести')

    def toggle(self):
        if self.timer is not None:
            self.pause()
            return
        if self.slider.get() >= self.days:
            self.slider.set(0)
        self.play.configure(text='Пауза')
        self.tick()

    def tick(self):
        self.timer = None
        self.slider.set(min(self.days, self.slider.get() + .25))
        if self.slider.get() >= self.days:
            self.pause()
        else:
            self.timer = self.root.after(150, self.tick)


if __name__ == '__main__':
    root = tk.Tk()
    Stand(root)
    root.mainloop()

