"""
TickTask - Легкий менеджер задач в стиле TickTick/Singularity
Требования:
1. Быстрый запуск
2. Сворачивание в трей
3. Работает на Windows
4. Списки задач слева
5. Создание задач внутри списка и без списка
6. Отметка выполнения
7. Настраиваемые напоминания
8. Быстрый ввод задач через инпут
9. Чекбоксы для отметки выполнения
10. Календарь для выбора даты
11. Визуальный выбор времени
12. Кнопка "круглого времени"
"""

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
import threading
import time
import math

# Попытка импорта для работы в трее
try:
    import pystray
    from pystray import Icon as icon, MenuItem as item, Menu
    from PIL import Image, ImageDraw
    HAS_PYSTRAY = True
except ImportError:
    HAS_PYSTRAY = False

# Попытка импорта календаря
try:
    from tkcalendar import Calendar
    HAS_CALENDAR = True
except ImportError:
    HAS_CALENDAR = False

class Task:
    """Класс задачи"""
    def __init__(self, title, due_date=None, due_time=None, reminder=None, 
                 completed=False, task_id=None):
        self.id = task_id or datetime.now().timestamp()
        self.title = title
        self.due_date = due_date  # Формат: "YYYY-MM-DD"
        self.due_time = due_time  # Формат: "HH:MM"
        self.reminder = reminder  # Минут до напоминания
        self.completed = completed
        self.created_at = datetime.now().isoformat()
    
    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'due_date': self.due_date,
            'due_time': self.due_time,
            'reminder': self.reminder,
            'completed': self.completed,
            'created_at': self.created_at
        }
    
    @classmethod
    def from_dict(cls, data):
        return cls(
            title=data['title'],
            due_date=data.get('due_date'),
            due_time=data.get('due_time'),
            reminder=data.get('reminder'),
            completed=data.get('completed', False),
            task_id=data.get('id')
        )

class TaskList:
    """Класс списка задач"""
    def __init__(self, name, tasks=None, list_id=None):
        self.id = list_id or datetime.now().timestamp()
        self.name = name
        self.tasks = tasks or []
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'tasks': [t.to_dict() for t in self.tasks]
        }
    
    @classmethod
    def from_dict(cls, data):
        tasks = [Task.from_dict(t) for t in data.get('tasks', [])]
        return cls(name=data['name'], tasks=tasks, list_id=data.get('id'))

class ReminderManager:
    """Менеджер напоминаний"""
    def __init__(self, app):
        self.app = app
        self.running = True
        self.thread = threading.Thread(target=self.check_reminders, daemon=True)
        self.thread.start()
    
    def check_reminders(self):
        """Проверка напоминаний в фоновом режиме"""
        while self.running:
            now = datetime.now()
            for task_list in self.app.data['lists']:
                for task in task_list.tasks:
                    if not task.completed and task.due_date and task.due_time and task.reminder:
                        try:
                            due_datetime = datetime.strptime(f"{task.due_date} {task.due_time}", "%Y-%m-%d %H:%M")
                            reminder_time = due_datetime - timedelta(minutes=task.reminder)
                            
                            if now >= reminder_time and now <= due_datetime:
                                self.show_reminder(task, task_list.name)
                        except ValueError:
                            pass
            time.sleep(30)  # Проверка каждые 30 секунд
    
    def show_reminder(self, task, list_name):
        """Показ напоминания"""
        if hasattr(self.app, 'root'):
            self.app.root.after(0, lambda: messagebox.showinfo(
                "Напоминание",
                f"Список: {list_name}\nЗадача: {task.title}\nВремя: {task.due_time}"
            ))

class TaskApp:
    """Основное приложение"""
    
    def __init__(self):
        self.data_file = Path.home() / "ticktask_data.json"
        self.data = {'lists': []}
        self.load_data()
        
        # Создаем список по умолчанию если нет списков
        if not self.data['lists']:
            default_list = TaskList("Мои задачи")
            self.data['lists'].append(default_list)
            self.save_data()
        
        self.selected_list_id = None
        self.selected_task_id = None
        self.icon_instance = None
        
        self.setup_ui()
        
        # Запускаем менеджер напоминаний
        self.reminder_manager = ReminderManager(self)
        
        # Запускаем проверку системного трея
        if HAS_PYSTRAY:
            self.check_tray_support()
    
    def check_tray_support(self):
        """Проверка поддержки трея и запуск"""
        try:
            image = Image.new('RGB', (64, 64), color='red')
            dc = ImageDraw.Draw(image)
            dc.text((10, 10), "TT", fill=(255, 255, 255))
            
            menu = Menu(
                item('Показать', self.on_show, default=True),
                item('Выход', self.on_exit)
            )
            
            self.icon_instance = icon("ticktask", image, "TickTask", menu)
            
            # Запускаем иконку в отдельном потоке
            thread = threading.Thread(target=self.icon_instance.run, daemon=True)
            thread.start()
        except Exception as e:
            print(f"Трей не поддерживается: {e}")
    
    def setup_ui(self):
        """Настройка интерфейса"""
        self.root = tk.Tk()
        self.root.title("TickTask")
        self.root.geometry("1100x750")
        self.root.minsize(800, 550)
        
        # Настройка стиля с увеличенными шрифтами
        style = ttk.Style()
        style.theme_use('clam')
        
        # Увеличенные шрифты для всех элементов
        style.configure('TLabel', font=('Segoe UI', 13))
        style.configure('TButton', font=('Segoe UI', 12), padding=8)
        style.configure('TEntry', font=('Segoe UI', 13), padding=6)
        style.configure('Treeview', font=('Segoe UI', 13), rowheight=32)
        style.configure('Treeview.Heading', font=('Segoe UI', 12, 'bold'))
        style.configure('TLabelframe.Label', font=('Segoe UI', 13, 'bold'))
        style.configure('TLabelframe', font=('Segoe UI', 13, 'bold'), padding=10)
        style.configure('TCombobox', font=('Segoe UI', 13), padding=6)
        style.map('TButton', padding=[('active', (10, 8))])
        
        # Основной контейнер с большими отступами
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=12, pady=12)
        
        # Левая панель - списки
        left_panel = ttk.LabelFrame(main_frame, text="Списки задач")
        left_panel.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))
        
        self.lists_tree = ttk.Treeview(left_panel, selectmode='browse', height=18)
        self.lists_tree.pack(side=tk.LEFT, fill=tk.Y, expand=True)
        self.lists_tree.bind('<<TreeviewSelect>>', self.on_list_select)
        self.lists_tree.bind('<Double-1>', self.edit_list_name)
        
        # Кнопки управления списками
        lists_btn_frame = ttk.Frame(left_panel)
        lists_btn_frame.pack(side=tk.BOTTOM, fill=tk.X, pady=10)
        
        ttk.Button(lists_btn_frame, text="+ Новый список", command=self.add_list).pack(side=tk.LEFT, padx=4)
        ttk.Button(lists_btn_frame, text="✕ Удалить", command=self.delete_list).pack(side=tk.LEFT, padx=4)
        
        # Правая панель - задачи
        right_panel = ttk.LabelFrame(main_frame, text="Задачи")
        right_panel.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        
        # Панель быстрого ввода задачи
        quick_input_frame = ttk.Frame(right_panel)
        quick_input_frame.pack(side=tk.TOP, fill=tk.X, pady=(0, 10))
        
        ttk.Label(quick_input_frame, text="Быстрое добавление:").pack(side=tk.LEFT, padx=(0, 10))
        self.quick_task_var = tk.StringVar()
        self.quick_task_entry = ttk.Entry(quick_input_frame, textvariable=self.quick_task_var, width=60, font=('Segoe UI', 13))
        self.quick_task_entry.pack(side=tk.LEFT, padx=(0, 10))
        self.quick_task_entry.insert(0, "Создать задачу...")
        self.quick_task_entry.bind('<FocusIn>', self.on_quick_input_focus)
        self.quick_task_entry.bind('<Return>', self.on_quick_task_submit)
        
        ttk.Button(quick_input_frame, text="Добавить задачу", command=self.on_quick_task_submit).pack(side=tk.LEFT)
        
        # Панель инструментов задач
        tasks_toolbar = ttk.Frame(right_panel)
        tasks_toolbar.pack(side=tk.TOP, fill=tk.X, pady=10)
        
        ttk.Button(tasks_toolbar, text="+ Добавить задачу", command=self.add_task).pack(side=tk.LEFT, padx=4)
        ttk.Button(tasks_toolbar, text="✓ Отметить выполненной", command=self.toggle_complete).pack(side=tk.LEFT, padx=4)
        ttk.Button(tasks_toolbar, text="✕ Удалить задачу", command=self.delete_task).pack(side=tk.LEFT, padx=4)
        ttk.Button(tasks_toolbar, text="📝 Редактировать", command=self.edit_task).pack(side=tk.LEFT, padx=4)
        
        # Фильтры
        ttk.Label(tasks_toolbar, text="Фильтр:").pack(side=tk.LEFT, padx=(25, 8))
        self.filter_var = tk.StringVar(value="all")
        filter_combo = ttk.Combobox(tasks_toolbar, textvariable=self.filter_var, 
                                    values=["Все задачи", "Активные", "Завершенные"], state="readonly", width=16, font=('Segoe UI', 12))
        filter_combo.pack(side=tk.LEFT)
        filter_combo.bind('<<ComboboxSelected>>', self.apply_filter)
        
        # Дерево задач с чекбоксами
        self.tasks_tree = ttk.Treeview(right_panel, columns=('due_date', 'due_time', 'reminder'), 
                                       selectmode='browse', height=18)
        self.tasks_tree.heading('#0', text='Название задачи')
        self.tasks_tree.heading('due_date', text='Дата выполнения')
        self.tasks_tree.heading('due_time', text='Время')
        self.tasks_tree.heading('reminder', text='Напоминание')
        
        self.tasks_tree.column('#0', width=450, minwidth=300)
        self.tasks_tree.column('due_date', width=120, minwidth=80)
        self.tasks_tree.column('due_time', width=90, minwidth=70)
        self.tasks_tree.column('reminder', width=100, minwidth=80)
        
        self.tasks_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.tasks_tree.bind('<Double-1>', self.edit_task)
        self.tasks_tree.bind('<Return>', self.toggle_complete)
        
        # Обработка клика по чекбоксу (эмуляция через двойной клик на первый столбец)
        self.tasks_tree.bind('<Button-1>', self.on_task_click)
        
        # Полоса прокрутки
        scrollbar = ttk.Scrollbar(right_panel, orient=tk.VERTICAL, command=self.tasks_tree.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.tasks_tree.configure(yscrollcommand=scrollbar.set)
        
        # Статус бар
        self.status_var = tk.StringVar(value="Готов к работе")
        status_bar = ttk.Label(self.root, textvariable=self.status_var, relief=tk.SUNKEN, font=('Segoe UI', 12))
        status_bar.pack(side=tk.BOTTOM, fill=tk.X, pady=(8, 0))
        
        # Меню
        self.setup_menu()
        
        # Обработка закрытия окна
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        
        # Загрузка данных
        self.refresh_lists()
    
    def setup_menu(self):
        """Настройка меню"""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Файл", menu=file_menu)
        file_menu.add_command(label="Свернуть в трей", command=self.minimize_to_tray)
        file_menu.add_separator()
        file_menu.add_command(label="Выход", command=self.on_exit)
        
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Помощь", menu=help_menu)
        help_menu.add_command(label="О программе", command=self.show_about)
    
    def load_data(self):
        """Загрузка данных из файла"""
        if self.data_file.exists():
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.data['lists'] = [TaskList.from_dict(l) for l in data.get('lists', [])]
            except Exception as e:
                messagebox.showerror("Ошибка", f"Не удалось загрузить данные: {e}")
    
    def save_data(self):
        """Сохранение данных в файл"""
        try:
            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump({'lists': [l.to_dict() for l in self.data['lists']]}, f, ensure_ascii=False, indent=2)
            self.status_var.set("Данные сохранены")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить данные: {e}")
    
    def refresh_lists(self):
        """Обновление списка списков"""
        self.lists_tree.delete(*self.lists_tree.get_children())
        for task_list in self.data['lists']:
            task_count = len([t for t in task_list.tasks if not t.completed])
            display_name = f"{task_list.name} ({task_count})"
            self.lists_tree.insert('', tk.END, iid=str(task_list.id), text=display_name, 
                                   values=(task_list.id,))
        
        if not self.selected_list_id and self.data['lists']:
            self.selected_list_id = self.data['lists'][0].id
            self.lists_tree.selection_set(str(self.selected_list_id))
            self.refresh_tasks()
    
    def refresh_tasks(self):
        """Обновление списка задач"""
        self.tasks_tree.delete(*self.tasks_tree.get_children())
        
        current_list = self.get_current_list()
        if not current_list:
            return
        
        filter_type = self.filter_var.get()
        
        for task in current_list.tasks:
            if filter_type == "Активные" and task.completed:
                continue
            if filter_type == "Завершенные" and not task.completed:
                continue
            
            tags = ('completed',) if task.completed else ()
            reminder_text = f"{task.reminder} мин" if task.reminder else ""
            
            # Добавляем значок чекбокса перед названием задачи
            checkbox = "☐ " if not task.completed else "☑ "
            display_title = checkbox + task.title
            
            self.tasks_tree.insert('', tk.END, iid=str(task.id), text=display_title,
                                   values=(task.due_date or "", task.due_time or "", reminder_text),
                                   tags=tags)
        
        self.tasks_tree.tag_configure('completed', foreground='gray')
        self.update_status()
    
    def get_current_list(self):
        """Получение текущего списка"""
        if not self.selected_list_id:
            return None
        for task_list in self.data['lists']:
            if str(task_list.id) == str(self.selected_list_id):
                return task_list
        return None
    
    def get_selected_task(self):
        """Получение выбранной задачи"""
        selection = self.tasks_tree.selection()
        if not selection:
            return None, None
        
        task_id = selection[0]
        current_list = self.get_current_list()
        if not current_list:
            return None, None
        
        for task in current_list.tasks:
            if str(task.id) == task_id:
                return task, current_list
        return None, None
    
    def on_list_select(self, event):
        """Обработка выбора списка"""
        selection = self.lists_tree.selection()
        if selection:
            self.selected_list_id = selection[0]
            self.refresh_tasks()
    
    def on_quick_input_focus(self, event):
        """Очистка плейсхолдера при фокусе"""
        if self.quick_task_var.get() == "Создать задачу":
            self.quick_task_var.set("")
    
    def on_quick_task_submit(self, event=None):
        """Быстрое добавление задачи"""
        title = self.quick_task_var.get().strip()
        if not title or title == "Создать задачу":
            return
        
        current_list = self.get_current_list()
        if not current_list:
            messagebox.showwarning("Предупреждение", "Выберите список для добавления задачи")
            return
        
        task = Task(title=title)
        current_list.tasks.append(task)
        self.save_data()
        self.refresh_tasks()
        self.quick_task_var.set("")
        self.quick_task_entry.focus()
    
    def on_task_click(self, event):
        """Обработка клика по задаче для эмуляции чекбокса"""
        # Определяем область клика (первый столбец - название задачи)
        region = self.tasks_tree.identify("region", event.x, event.y)
        item = self.tasks_tree.identify_row(event.y)
        
        # Если клик в области текста первого столбца, переключаем статус
        if region == "tree" and item:
            # Находим задачу и переключаем её статус
            for task_list in self.data['lists']:
                if str(task_list.id) == str(self.selected_list_id):
                    for task in task_list.tasks:
                        if str(task.id) == item:
                            # Переключаем только если клик близко к началу (где чекбокс)
                            if event.x < 30:
                                task.completed = not task.completed
                                self.save_data()
                                self.refresh_tasks()
                                return
                            else:
                                # Иначе просто выбираем задачу
                                self.tasks_tree.selection_set(item)
                                return
    
    def add_list(self):
        """Добавление нового списка"""
        name = simpledialog.askstring("Новый список", "Введите название списка:")
        if name:
            new_list = TaskList(name)
            self.data['lists'].append(new_list)
            self.save_data()
            self.refresh_lists()
            self.lists_tree.selection_set(str(new_list.id))
    
    def delete_list(self):
        """Удаление списка"""
        if not self.selected_list_id:
            messagebox.showwarning("Предупреждение", "Выберите список для удаления")
            return
        
        if len(self.data['lists']) <= 1:
            messagebox.showwarning("Предупреждение", "Нельзя удалить последний список")
            return
        
        if messagebox.askyesno("Подтверждение", "Удалить выбранный список и все задачи?"):
            self.data['lists'] = [l for l in self.data['lists'] if str(l.id) != str(self.selected_list_id)]
            self.save_data()
            self.selected_list_id = self.data['lists'][0].id if self.data['lists'] else None
            self.refresh_lists()
    
    def edit_list_name(self, event):
        """Редактирование названия списка"""
        selection = self.lists_tree.selection()
        if not selection:
            return
        
        current_list = None
        for task_list in self.data['lists']:
            if str(task_list.id) == selection[0]:
                current_list = task_list
                break
        
        if current_list:
            new_name = simpledialog.askstring("Переименовать", "Новое название:", initialvalue=current_list.name)
            if new_name:
                current_list.name = new_name
                self.save_data()
                self.refresh_lists()
    
    def add_task(self):
        """Добавление новой задачи"""
        current_list = self.get_current_list()
        if not current_list:
            messagebox.showwarning("Предупреждение", "Выберите список для добавления задачи")
            return
        
        dialog = TaskDialog(self.root, "Новая задача")
        if dialog.result:
            task = Task(
                title=dialog.result['title'],
                due_date=dialog.result['due_date'],
                due_time=dialog.result['due_time'],
                reminder=dialog.result['reminder']
            )
            current_list.tasks.append(task)
            self.save_data()
            self.refresh_tasks()
    
    def edit_task(self, event=None):
        """Редактирование задачи"""
        task, task_list = self.get_selected_task()
        if not task:
            return
        
        dialog = TaskDialog(self.root, "Изменить задачу", 
                           title=task.title,
                           due_date=task.due_date,
                           due_time=task.due_time,
                           reminder=task.reminder)
        
        if dialog.result:
            task.title = dialog.result['title']
            task.due_date = dialog.result['due_date']
            task.due_time = dialog.result['due_time']
            task.reminder = dialog.result['reminder']
            self.save_data()
            self.refresh_tasks()
    
    def toggle_complete(self, event=None):
        """Переключение статуса выполнения"""
        task, _ = self.get_selected_task()
        if task:
            task.completed = not task.completed
            self.save_data()
            self.refresh_tasks()
    
    def delete_task(self):
        """Удаление задачи"""
        task, task_list = self.get_selected_task()
        if not task:
            return
        
        if messagebox.askyesno("Подтверждение", "Удалить задачу?"):
            task_list.tasks = [t for t in task_list.tasks if str(t.id) != str(task.id)]
            self.save_data()
            self.refresh_tasks()
    
    def apply_filter(self, event=None):
        """Применение фильтра"""
        self.refresh_tasks()
    
    def update_status(self):
        """Обновление статусной строки"""
        current_list = self.get_current_list()
        if current_list:
            total = len(current_list.tasks)
            completed = len([t for t in current_list.tasks if t.completed])
            self.status_var.set(f"Задач: {total} | Выполнено: {completed}")
    
    def minimize_to_tray(self):
        """Сворачивание в трей"""
        if HAS_PYSTRAY and self.icon_instance:
            self.root.withdraw()
        else:
            self.root.iconify()
    
    def on_show(self, icon, item):
        """Показ окна из трея"""
        self.root.after(0, self.root.deiconify)
        self.root.after(0, self.root.focus_force)
        self.root.after(0, self.root.lift)
    
    def on_close(self):
        """Обработка закрытия окна"""
        if HAS_PYSTRAY and self.icon_instance:
            self.minimize_to_tray()
        else:
            self.on_exit()
    
    def on_exit(self, icon=None, item=None):
        """Выход из приложения"""
        if self.icon_instance:
            self.icon_instance.stop()
        self.reminder_manager.running = False
        self.save_data()
        self.root.destroy()
        if icon:
            icon.stop()
        sys.exit(0)
    
    def show_about(self):
        """О программе"""
        messagebox.showinfo("О программе", 
                           "TickTask v1.0\n\n"
                           "Легкий менеджер задач:\n"
                           "- Быстрый запуск\n"
                           "- Работа в трее\n"
                           "- Списки задач\n"
                           "- Напоминания\n"
                           "- Гибкое создание задач")
    
    def run(self):
        """Запуск приложения"""
        self.root.mainloop()


class TaskDialog(simpledialog.Dialog):
    """Диалог создания/редактирования задачи"""
    
    def __init__(self, parent, title, **kwargs):
        self.init_title = kwargs.get('title', '')
        self.init_due_date = kwargs.get('due_date', '')
        self.init_due_time = kwargs.get('due_time', '')
        self.init_reminder = kwargs.get('reminder', '')
        self.result = None
        super().__init__(parent, title)
    
    def body(self, master):
        """Создание элементов диалога"""
        # Увеличенные шрифты для диалога
        style = ttk.Style()
        style.configure('TaskDialog.TLabel', font=('Segoe UI', 13))
        style.configure('TaskDialog.TButton', font=('Segoe UI', 12), padding=6)
        style.configure('TaskDialog.TEntry', font=('Segoe UI', 13), padding=6)
        
        ttk.Label(master, text="Название:", style='TaskDialog.TLabel').grid(row=0, column=0, sticky=tk.W, pady=8, padx=(0, 10))
        self.title_entry = ttk.Entry(master, width=50, font=('Segoe UI', 13))
        self.title_entry.grid(row=0, column=1, pady=8, padx=(0, 10))
        self.title_entry.insert(0, self.init_title)
        self.title_entry.focus()
        
        # Дата с кнопкой календаря
        date_frame = ttk.Frame(master)
        date_frame.grid(row=1, column=1, sticky=tk.W, pady=8, padx=(0, 10))
        
        self.date_entry = ttk.Entry(date_frame, width=15, font=('Segoe UI', 13))
        self.date_entry.pack(side=tk.LEFT)
        self.date_entry.insert(0, self.init_due_date)
        
        ttk.Button(date_frame, text="📅 Календарь", command=self.show_calendar, style='TaskDialog.TButton').pack(side=tk.LEFT, padx=(8, 0))
        
        ttk.Label(master, text="Дата (ГГГГ-ММ-ДД):", style='TaskDialog.TLabel').grid(row=1, column=0, sticky=tk.W, pady=8, padx=(0, 10))
        
        # Время с визуальным селектором и кнопкой круглого времени
        time_frame = ttk.Frame(master)
        time_frame.grid(row=2, column=1, sticky=tk.W, pady=8, padx=(0, 10))
        
        self.time_entry = ttk.Entry(time_frame, width=12, font=('Segoe UI', 13))
        self.time_entry.pack(side=tk.LEFT)
        self.time_entry.insert(0, self.init_due_time)
        
        ttk.Button(time_frame, text="⏰ Выбор времени", command=self.show_time_picker, style='TaskDialog.TButton').pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(time_frame, text="🕐 Круглое время", command=self.set_round_time, style='TaskDialog.TButton').pack(side=tk.LEFT, padx=(8, 0))
        
        ttk.Label(master, text="Время (ЧЧ:ММ):", style='TaskDialog.TLabel').grid(row=2, column=0, sticky=tk.W, pady=8, padx=(0, 10))
        
        ttk.Label(master, text="Напоминание (мин):", style='TaskDialog.TLabel').grid(row=3, column=0, sticky=tk.W, pady=8, padx=(0, 10))
        self.reminder_entry = ttk.Entry(master, width=20, font=('Segoe UI', 13))
        self.reminder_entry.grid(row=3, column=1, sticky=tk.W, pady=8, padx=(0, 10))
        self.reminder_entry.insert(0, str(self.init_reminder) if self.init_reminder else "")
        
        # Кнопки быстрых действий
        btn_frame = ttk.Frame(master)
        btn_frame.grid(row=4, column=0, columnspan=2, pady=15)
        
        ttk.Button(btn_frame, text="📅 Сегодня", command=self.set_today, style='TaskDialog.TButton').pack(side=tk.LEFT, padx=6)
        ttk.Button(btn_frame, text="📅 Завтра", command=self.set_tomorrow, style='TaskDialog.TButton').pack(side=tk.LEFT, padx=6)
        ttk.Button(btn_frame, text="⏰ Сейчас", command=self.set_current_time, style='TaskDialog.TButton').pack(side=tk.LEFT, padx=6)
        
        return self.title_entry
    
    def show_calendar(self):
        """Показать календарь для выбора даты"""
        # Создаем всплывающее окно с календарем
        cal_window = tk.Toplevel(self.parent)
        cal_window.title("Выберите дату")
        cal_window.transient(self.parent)
        cal_window.grab_set()
        
        # Пытаемся использовать tkcalendar если доступен, иначе создаем простой календарь
        if HAS_CALENDAR:
            cal = Calendar(cal_window, selectmode='day', date_pattern='yyyy-mm-dd')
            cal.pack(padx=10, pady=10)
            
            def on_select():
                selected_date = cal.get_date()
                self.date_entry.delete(0, tk.END)
                self.date_entry.insert(0, selected_date)
                cal_window.destroy()
        else:
            # Простой календарь на основе tkinter
            self.create_simple_calendar(cal_window)
            return
        
        ttk.Button(cal_window, text="OK", command=on_select).pack(pady=10)
        
        # Центрируем окно
        cal_window.update_idletasks()
        x = self.parent.winfo_x() + 200
        y = self.parent.winfo_y() + 100
        cal_window.geometry(f"+{x}+{y}")
    
    def create_simple_calendar(self, window):
        """Создать простой календарь без внешних зависимостей"""
        from calendar import monthrange
        
        current = datetime.now()
        if self.init_due_date:
            try:
                current = datetime.strptime(self.init_due_date, "%Y-%m-%d")
            except:
                pass
        
        year = current.year
        month = current.month
        
        def update_calendar(y, m):
            # Очистка предыдущего календаря
            for widget in window.winfo_children():
                widget.destroy()
            
            # Заголовок
            month_name = datetime(y, m, 1).strftime("%B %Y")
            ttk.Label(window, text=month_name, font=('Arial', 12, 'bold')).grid(row=0, column=0, columnspan=7, pady=10)
            
            # Дни недели
            days = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс']
            for i, day in enumerate(days):
                ttk.Label(window, text=day, relief=tk.RIDGE).grid(row=1, column=i, sticky='nsew')
            
            # Дни месяца
            first_day, num_days = monthrange(y, m)
            first_day = (first_day - 1) % 7  # Корректировка для понедельника
            
            day = 1
            for row in range(2, 8):
                for col in range(7):
                    if row == 2 and col < first_day:
                        continue
                    if day > num_days:
                        break
                    
                    btn = ttk.Button(window, text=str(day), 
                                    command=lambda d=day: self.select_date(y, m, d, window))
                    btn.grid(row=row, column=col, sticky='nsew', padx=1, pady=1)
                    day += 1
            
            # Навигация
            nav_frame = ttk.Frame(window)
            nav_frame.grid(row=8, column=0, columnspan=7, pady=10)
            
            ttk.Button(nav_frame, text="<", command=lambda: prev_month()).pack(side=tk.LEFT, padx=10)
            ttk.Button(nav_frame, text="Сегодня", command=lambda: goto_today()).pack(side=tk.LEFT, padx=10)
            ttk.Button(nav_frame, text=">", command=lambda: next_month()).pack(side=tk.LEFT, padx=10)
        
        def prev_month():
            nonlocal year, month
            month -= 1
            if month < 1:
                month = 12
                year -= 1
            update_calendar(year, month)
        
        def next_month():
            nonlocal year, month
            month += 1
            if month > 12:
                month = 1
                year += 1
            update_calendar(year, month)
        
        def goto_today():
            nonlocal year, month
            today = datetime.now()
            year, month = today.year, today.month
            update_calendar(year, month)
        
        update_calendar(year, month)
    
    def select_date(self, year, month, day, window):
        """Выбор даты из календаря"""
        date_str = f"{year:04d}-{month:02d}-{day:02d}"
        self.date_entry.delete(0, tk.END)
        self.date_entry.insert(0, date_str)
        window.destroy()
    
    def show_time_picker(self):
        """Показать визуальный селектор времени (в стиле Android/iOS)"""
        time_window = tk.Toplevel(self.parent)
        time_window.title("Выберите время")
        time_window.transient(self.parent)
        time_window.grab_set()
        
        # Увеличенные шрифты для селектора времени
        style = ttk.Style()
        style.configure('TimePicker.TLabel', font=('Segoe UI', 13))
        style.configure('TimePicker.TButton', font=('Segoe UI', 12), padding=6)
        style.configure('TimePicker.TSpinbox', font=('Segoe UI', 14), padding=6)
        
        # Текущее время или заданное
        try:
            if self.init_due_time:
                hours, minutes = map(int, self.init_due_time.split(':'))
            else:
                now = datetime.now()
                hours, minutes = now.hour, now.minute
        except:
            hours, minutes = 12, 0
        
        var_hours = tk.IntVar(value=hours)
        var_minutes = tk.IntVar(value=minutes)
        
        # Аналоговые часы (увеличенные)
        canvas = tk.Canvas(time_window, width=280, height=280, bg='white')
        canvas.pack(pady=15)
        
        # Рисуем циферблат
        cx, cy, r = 140, 140, 110
        for i in range(12):
            angle = math.radians(i * 30 - 90)
            x = cx + r * math.cos(angle)
            y = cy + r * math.sin(angle)
            canvas.create_text(x, y, text=str(i if i != 0 else 12), font=('Segoe UI', 16, 'bold'))
        
        # Часовая стрелка
        def draw_clock():
            canvas.delete("hands")
            h_angle = math.radians(var_hours.get() * 30 - 90)
            m_angle = math.radians(var_minutes.get() * 6 - 90)
            
            # Часовая стрелка
            hx = cx + (r-40) * math.cos(h_angle)
            hy = cy + (r-40) * math.sin(h_angle)
            canvas.create_line(cx, cy, hx, hy, fill='blue', width=5, tags="hands")
            canvas.create_oval(cx-8, cy-8, cx+8, cy+8, fill='blue', tags="hands")
            
            # Минутная стрелка
            mx = cx + (r-15) * math.cos(m_angle)
            my = cy + (r-15) * math.sin(m_angle)
            canvas.create_line(cx, cy, mx, my, fill='green', width=3, tags="hands")
        
        draw_clock()
        
        # Цифровые спиннеры (увеличенные)
        spin_frame = ttk.Frame(time_window)
        spin_frame.pack(pady=15)
        
        ttk.Label(spin_frame, text="Часы:", style='TimePicker.TLabel').pack(side=tk.LEFT, padx=10)
        hour_spin = ttk.Spinbox(spin_frame, from_=0, to=23, width=6, textvariable=var_hours, command=draw_clock, style='TimePicker.TSpinbox', font=('Segoe UI', 16))
        hour_spin.pack(side=tk.LEFT, padx=5)
        
        ttk.Label(spin_frame, text=":", style='TimePicker.TLabel').pack(side=tk.LEFT)
        
        ttk.Label(spin_frame, text="Минуты:", style='TimePicker.TLabel').pack(side=tk.LEFT, padx=(15, 5))
        minute_spin = ttk.Spinbox(spin_frame, from_=0, to=59, width=6, textvariable=var_minutes, command=draw_clock, style='TimePicker.TSpinbox', font=('Segoe UI', 16))
        minute_spin.pack(side=tk.LEFT, padx=5)
        
        # Быстрый выбор минут (0, 15, 30, 45) - увеличенные кнопки
        quick_min_frame = ttk.Frame(time_window)
        quick_min_frame.pack(pady=10)
        
        ttk.Label(quick_min_frame, text="Быстрый выбор:", style='TimePicker.TLabel').pack(side=tk.LEFT, padx=10)
        for m in [0, 15, 30, 45]:
            ttk.Button(quick_min_frame, text=f":{m:02d}", width=4,
                      command=lambda m=m: var_minutes.set(m), style='TimePicker.TButton').pack(side=tk.LEFT, padx=5)
        
        # Кнопка круглого времени
        def set_quick_round():
            now = datetime.now()
            rounded_hour = now.hour + 1
            if rounded_hour >= 24:
                rounded_hour = 0
            var_hours.set(rounded_hour)
            var_minutes.set(0)
        
        ttk.Button(time_window, text="🕐 След. час", command=set_quick_round, style='TimePicker.TButton').pack(pady=5)
        
        def on_ok():
            h = var_hours.get()
            m = var_minutes.get()
            self.time_entry.delete(0, tk.END)
            self.time_entry.insert(0, f"{h:02d}:{m:02d}")
            time_window.destroy()
        
        ttk.Button(time_window, text="✓ Готово", command=on_ok, style='TimePicker.TButton').pack(pady=15)
        
        # Центрируем окно
        time_window.update_idletasks()
        x = self.parent.winfo_x() + 200
        y = self.parent.winfo_y() + 100
        time_window.geometry(f"+{x}+{y}")
    
    def set_round_time(self):
        """Установить ближайшее круглое время"""
        now = datetime.now()
        # Округляем до следующего часа
        rounded_hour = now.hour + 1
        rounded_minute = 0
        
        if rounded_hour >= 24:
            rounded_hour = 0
        
        self.time_entry.delete(0, tk.END)
        self.time_entry.insert(0, f"{rounded_hour:02d}:{rounded_minute:02d}")
    
    def set_today(self):
        """Установить сегодняшнюю дату"""
        self.date_entry.delete(0, tk.END)
        self.date_entry.insert(0, datetime.now().strftime("%Y-%m-%d"))
    
    def set_tomorrow(self):
        """Установить завтрашнюю дату"""
        tomorrow = datetime.now() + timedelta(days=1)
        self.date_entry.delete(0, tk.END)
        self.date_entry.insert(0, tomorrow.strftime("%Y-%m-%d"))
    
    def set_current_time(self):
        """Установить текущее время"""
        self.time_entry.delete(0, tk.END)
        self.time_entry.insert(0, datetime.now().strftime("%H:%M"))
    
    def validate(self):
        """Проверка введенных данных"""
        if not self.title_entry.get().strip():
            messagebox.showwarning("Предупреждение", "Введите название задачи")
            return False
        return True
    
    def apply(self):
        """Применение результатов"""
        title = self.title_entry.get().strip()
        due_date = self.date_entry.get().strip() or None
        due_time = self.time_entry.get().strip() or None
        
        reminder = None
        reminder_text = self.reminder_entry.get().strip()
        if reminder_text:
            try:
                reminder = int(reminder_text)
            except ValueError:
                reminder = None
        
        self.result = {
            'title': title,
            'due_date': due_date,
            'due_time': due_time,
            'reminder': reminder
        }


def install_requirements():
    """Установка зависимостей"""
    import subprocess
    
    requirements = []
    
    if not HAS_PYSTRAY:
        requirements.extend(['pystray', 'Pillow'])
    
    if requirements:
        print("Установка зависимостей...")
        subprocess.check_call([sys.executable, '-m', 'pip', 'install'] + requirements)
        print("Зависимости установлены!")


if __name__ == "__main__":
    # Установка зависимостей при необходимости
    if not HAS_PYSTRAY:
        try:
            install_requirements()
            import pystray
            from pystray import Icon as icon, MenuItem as item, Menu
            from PIL import Image, ImageDraw
            HAS_PYSTRAY = True
        except Exception as e:
            print(f"Не удалось установить зависимости для трея: {e}")
            print("Приложение будет работать без поддержки трея")
    
    app = TaskApp()
    app.run()
