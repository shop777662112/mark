import sys
import json
from PySide6.QtCore import Qt, Signal, QTimer, QThread
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QFileDialog, 
                              QLineEdit, QTableWidget, QTableWidgetItem, 
                              QHeaderView, QAbstractItemView, QApplication,
                              QComboBox, QMessageBox)
from qfluentwidgets import (PrimaryPushButton, StrongBodyLabel, TitleLabel, 
                           MessageBox, SearchLineEdit, FluentIcon as FIF, 
                           InfoBar, InfoBarPosition, ElevatedCardWidget,
                           PrimaryToolButton, CardWidget, BodyLabel)

from .marks_table_manager import MarksTableManager
from .marks_data_worker import MarksDataWorker
from .marks_filters_manager import MarksFiltersManager
from .marks_save_manager import MarksSaveManager
from .widgets.marks_line_edit import MarksLineEdit

class MarksEntryInterface(QWidget):
    """
    واجهة إدخال درجات الطلاب المحدثة مع دعم الأرقام الصحيحة
    """
    data_updated = Signal()

    def __init__(self, db_manager, permissions_manager, user_id, academic_year_id, allow_decimal_marks=False):
        super().__init__()
        self.db_manager = db_manager
        self.permissions_manager = permissions_manager
        self.user_id = user_id
        self.academic_year_id = academic_year_id
        self.allow_decimal_marks = allow_decimal_marks
        self.auto_save_enabled = True  # تفعيل الحفظ التلقائي
        self.auto_save_delay = 500  # تأخير 500 مللي ثانية قبل الحفظ

        # إدارة المكونات
        self.filters_manager = MarksFiltersManager(self)
        self.table_manager = MarksTableManager(self)
        self.save_manager = MarksSaveManager(self)
        
        # البيانات
        self.current_filters = {
            'department_id': None,
            'class_id': None,
            'section_id': None,
            'exam_id': None,
            'subject_id': None,
            'marks_status_filter': 'all'  ,
        }
        self.distribution_items = []
        self.students_data = []
        self.pending_changes = {}
        self.current_distribution_id = None
        self.exam_result_data = None
        
        # ثريدات الخلفية
        self.data_thread = None
        self.data_worker = None

        self.initUI()
        self.setup_connections()
        self.load_initial_data()

    def initUI(self):
        """تهيئة الواجهة"""
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(15)

        # شريط العنوان
        self.setup_header(main_layout)
        
        # الفلاتر
        self.filters_manager.setup_filters_single_row(main_layout)
        
        # معلومات التوزيع والدرجات
        self.setup_info_section(main_layout)
        
        # الجدول
        self.table_manager.create_marks_table()
        main_layout.addWidget(self.table_manager.table_container)

        # شريط الإحصائيات
        self.setup_stats_bar(main_layout)

        self.apply_styles()

    def setup_header(self, main_layout):
        """إعداد شريط العنوان والأزرار"""
        header_layout = QHBoxLayout()
        title_label = TitleLabel("إدخال درجات الطلاب")
        header_layout.addWidget(title_label)
        header_layout.addStretch()

        # أزرار الإجراءات
        buttons_layout = QHBoxLayout()
        
        # زر الحفظ التلقائي
        

        self.refresh_btn = PrimaryToolButton(FIF.SYNC, self)
        self.refresh_btn.setToolTip("تحديث البيانات")
        buttons_layout.addWidget(self.refresh_btn)

        self.export_btn = PrimaryToolButton(FIF.DOWNLOAD, self)
        self.export_btn.setToolTip("تصدير إلى Excel")
        buttons_layout.addWidget(self.export_btn)

        self.save_btn = PrimaryPushButton("حفظ الدرجات", self)
        self.save_btn.setIcon(FIF.SAVE)
        self.save_btn.setEnabled(False)
        buttons_layout.addWidget(self.save_btn)

        header_layout.addLayout(buttons_layout)
        main_layout.addLayout(header_layout)

    def setup_info_section(self, main_layout):
        """إعداد قسم المعلومات"""
        info_layout = QHBoxLayout()
        
        # بطاقة توزيع الدرجات
        self.distribution_card = CardWidget()
        distribution_layout = QVBoxLayout(self.distribution_card)
        distribution_layout.setContentsMargins(15, 10, 15, 10)
        
        self.distribution_label = BodyLabel("توزيع درجات لجميع الامتحانات...")
        distribution_layout.addWidget(self.distribution_label)
        
        info_layout.addWidget(self.distribution_card)

        # بطاقة معلومات الامتحان
        self.exam_info_card = CardWidget()
        exam_info_layout = QVBoxLayout(self.exam_info_card)
        exam_info_layout.setContentsMargins(15, 10, 15, 10)
        
        self.exam_info_label = BodyLabel("معلومات الامتحان: لم يتم التحديد...")
        exam_info_layout.addWidget(self.exam_info_label)
        
        info_layout.addWidget(self.exam_info_card)

        main_layout.addLayout(info_layout)

    def setup_stats_bar(self, main_layout):
        """إعداد شريط الإحصائيات"""
        stats_layout = QHBoxLayout()
        
        self.stats_label = StrongBodyLabel("اختر الفلاتر المناسبة لعرض الطلاب...")
        stats_layout.addWidget(self.stats_label)
        
        stats_layout.addStretch()
        
        self.loading_label = BodyLabel("")
        self.loading_label.setVisible(False)
        stats_layout.addWidget(self.loading_label)
        
        main_layout.addLayout(stats_layout)

    def setup_connections(self):
        """إعداد جميع الاتصالات"""
        # اتصالات الفلاتر
        self.filters_manager.department_filter.currentIndexChanged.connect(self.on_department_changed)
        self.filters_manager.class_filter.currentIndexChanged.connect(self.on_class_changed)
        self.filters_manager.section_filter.currentIndexChanged.connect(self.on_section_changed)
        self.filters_manager.exam_filter.currentIndexChanged.connect(self.on_exam_changed)
        self.filters_manager.subject_filter.currentIndexChanged.connect(self.on_subject_changed)
        self.filters_manager.marks_status_filter.currentIndexChanged.connect(self.on_marks_status_changed)
        self.filters_manager.search_input.textChanged.connect(self.apply_filters)
        
        # اتصالات الأزرار
        self.refresh_btn.clicked.connect(self.refresh_data)
        self.save_btn.clicked.connect(self.save_marks)
        self.export_btn.clicked.connect(self.export_to_excel)

    def apply_styles(self):
        """تطبيق الأنماط على العناصر"""
        self.table_manager.table_widget.setAlternatingRowColors(True)
        self.save_btn.setEnabled(False)
        self.export_btn.setEnabled(self.permissions_manager.can_print('marks'))

    def load_initial_data(self):
        """تحميل البيانات الأولية للفلاتر"""
        self.filters_manager.load_initial_data(self.db_manager, self.academic_year_id)

    # ========== معالجات الأحداث ==========

    def on_department_changed(self):
        """معالجة تغيير القسم"""
        department_id = self.filters_manager.department_filter.currentData()
        self.current_filters['department_id'] = department_id
        
        if department_id:
            self.filters_manager.load_classes_for_department(department_id, self.db_manager)
        else:
            self.filters_manager.clear_secondary_filters()

    def on_class_changed(self):
        """معالجة تغيير الفصل"""
        class_id = self.filters_manager.class_filter.currentData()
        self.current_filters['class_id'] = class_id
        
        if class_id:
            self.filters_manager.load_sections_for_class(class_id, self.db_manager, self.academic_year_id)
            self.filters_manager.load_subjects_for_class(class_id, self.db_manager)
        else:
            self.filters_manager.clear_section_subject_filters()

    def on_section_changed(self):
        """معالجة تغيير الشعبة"""
        self.current_filters['section_id'] = self.filters_manager.section_filter.currentData()
        self.check_filters_and_load()

    def on_exam_changed(self):
        """معالجة تغيير الامتحان"""
        exam_id = self.filters_manager.exam_filter.currentData()
        self.current_filters['exam_id'] = exam_id
        
        if exam_id:
            self.load_exam_result_info(exam_id)
            self.check_filters_and_load()
        else:
            self.exam_info_label.setText("معلومات الامتحان: لم يتم التحديد...")
            self.table_manager.clear_table()

    def on_subject_changed(self):
        """معالجة تغيير المادة"""
        subject_id = self.filters_manager.subject_filter.currentData()
        self.current_filters['subject_id'] = subject_id
        
        if subject_id:
            self.load_distribution_for_subject()
            self.check_filters_and_load()
        else:
            self.table_manager.clear_table()


    def on_marks_status_changed(self):
        """معالجة تغيير فلتر حالة الدرجات"""
        # القيمة المخزنة هي 'all', 'has_marks', 'no_marks', 'mixed'
        marks_status = self.filters_manager.marks_status_filter.currentData()
        self.current_filters['marks_status_filter'] = marks_status
        
        # إذا كانت الفلاتر الأساسية مكتملة، قم بإعادة تحميل الطلاب
        self.check_filters_and_load()        

    def load_distribution_for_subject(self):
        """تحميل توزيع الدرجات للمادة"""
        try:
            distribution = self.db_manager.get_unified_grade_distribution(self.academic_year_id)
            
            if distribution:
                distribution_id, academic_year_id, max_grade, min_grade, passing_grade, created_at, modified_at, created_by, modified_by = distribution
                self.current_distribution_id = distribution_id
                
                self.distribution_items = self.db_manager.get_distribution_items(distribution_id)
                self.update_distribution_info(max_grade, passing_grade)
            else:
                self.distribution_items = []
                self.distribution_label.setText("⚠️ لم يتم تعيين توزيع درجات")
                
        except Exception as e:
            self.show_error(f"خطأ في تحميل توزيع الدرجات: {str(e)}")

    def load_exam_result_info(self, exam_id):
        """تحميل معلومات result من جدول exams"""
        try:
            exam_data = self.db_manager.get_exam_by_id(exam_id)
            if exam_data:
                self.exam_result_data = exam_data[5]
                exam_name = exam_data[3]
                
                if self.exam_result_data:
                    self.exam_info_label.setText(f"الامتحان: {exam_name} |  {self.exam_result_data}")
                else:
                    self.exam_info_label.setText(f"الامتحان: {exam_name}")
            else:
                self.exam_result_data = None
                self.exam_info_label.setText("معلومات الامتحان: غير متاحة")
                
        except Exception as e:
            self.show_error(f"خطأ في تحميل معلومات الامتحان: {str(e)}")

    def check_filters_and_load(self):
        """التحقق من اكتمال الفلاتر وتحميل البيانات"""
        required_filters = ['department_id', 'class_id', 'exam_id', 'subject_id']
        if all(self.current_filters[filter] for filter in required_filters):
            self.load_students_and_marks_async()
        else:
            self.table_manager.clear_table()

    def load_students_and_marks_async(self):
        """تحميل الطلاب ودرجاتهم في خلفية"""
        if not self.permissions_manager.can_view('marks'):
            self.show_warning("ليس لديك صلاحية عرض الدرجات")
            return

        self.show_loading("جاري تحميل الطلاب والدرجات...")
        
        # إلغاء أي عملية سابقة
        if self.data_thread and self.data_thread.isRunning():
            self.data_thread.quit()
            self.data_thread.wait()

        # إنشاء ثريد جديد
        self.data_thread = QThread()
        self.data_worker = MarksDataWorker(
            self.db_manager,
            self.current_filters,
            self.academic_year_id
        )
        
        self.data_worker.moveToThread(self.data_thread)
        self.data_worker.finished.connect(self.on_students_loaded)
        self.data_worker.error.connect(self.on_loading_error)
        
        self.data_thread.started.connect(self.data_worker.load_students)
        self.data_thread.start()

    def on_students_loaded(self, students_data):
        """عند اكتمال تحميل البيانات"""
        self.data_thread.quit()
        self.data_thread.wait()
        
        self.students_data = students_data
        self.table_manager.populate_marks_table(
            self.students_data, 
            self.distribution_items,
            self.current_filters,
            self.db_manager,
            self.allow_decimal_marks
        )
        self.hide_loading()
        self.update_stats()

    def on_loading_error(self, error_message):
        """عند حدوث خطأ في التحميل"""
        self.data_thread.quit()
        self.data_thread.wait()
        self.hide_loading()
        self.show_error(f"خطأ في تحميل البيانات: {error_message}")

    def on_mark_changed(self, value, line_edit):
        """معالجة تغيير الدرجة"""
        self.save_manager.handle_mark_change(value, line_edit, self.pending_changes)

    def save_marks(self):
        """حفظ التغييرات"""
        self.save_manager.save_marks(self.pending_changes, self.current_filters)

    def export_to_excel(self):
        """تصدير البيانات إلى Excel"""
        self.table_manager.export_to_excel(
            self.current_filters,
            self.distribution_items,
            self.permissions_manager.can_print('marks')
        )

    def refresh_data(self):
        """تحديث البيانات"""
        if all(self.current_filters.values()):
            self.load_students_and_marks_async()

    def apply_filters(self):
        """تطبيق فلاتر البحث"""
        search_text = self.filters_manager.search_input.text().strip().lower()
        self.table_manager.apply_filters(search_text)
        self.update_displayed_stats()

    def update_stats(self):
        """تحديث الإحصائيات"""
        total_students = len(self.students_data)
        pending_count = len(self.pending_changes)
        
        stats_text = f"إجمالي الطلاب: {total_students}"
        if pending_count > 0:
            stats_text += f" | التغييرات المعلقة: {pending_count}"
        
        self.stats_label.setText(stats_text)

    def update_displayed_stats(self):
        """تحديث الإحصائيات المعروضة"""
        visible_count = sum(1 for row in range(self.table_manager.table_widget.rowCount()) 
                          if not self.table_manager.table_widget.isRowHidden(row))
        
        total_count = self.table_manager.table_widget.rowCount()
        pending_count = len(self.pending_changes)
        
        stats_text = f"الطلاب المعروضين: {visible_count} من أصل {total_count}"
        if pending_count > 0:
            stats_text += f" | التغييرات المعلقة: {pending_count}"
        
        self.stats_label.setText(stats_text)

    def update_distribution_info(self, max_grade, passing_grade):
        """تحديث معلومات توزيع الدرجات"""
        if not self.distribution_items:
            return
            
        total_marks = sum(float(item[3]) for item in self.distribution_items)
        items_text = " + ".join([f"{item[2]} ({item[3]})" for item in self.distribution_items])
        
        info_text = f"التوزيع: {items_text} = {total_marks} | النجاح: {passing_grade}+"
        self.distribution_label.setText(info_text)

    def update_ui_state(self):
        """تحديث حالة الواجهة"""
        has_changes = len(self.pending_changes) > 0
        has_data = self.table_manager.table_widget.rowCount() > 0
        filters_complete = all(self.current_filters[filter] for filter in ['department_id', 'class_id', 'exam_id', 'subject_id'])
        
        self.save_btn.setEnabled(has_changes and self.permissions_manager.can_edit('marks') and filters_complete)
        self.export_btn.setEnabled(has_data and self.permissions_manager.can_print('marks'))


    def toggle_auto_save(self, enabled):
        """تفعيل/تعطيل الحفظ التلقائي"""
        self.auto_save_enabled = enabled
        if enabled:
            self.auto_save_btn.setToolTip("الحفظ التلقائي: مفعل")
            self.show_info("تم تفعيل الحفظ التلقائي")
        else:
            self.auto_save_btn.setToolTip("الحفظ التلقائي: معطل")
            self.show_info("تم تعطيل الحفظ التلقائي")

    def on_student_auto_saved(self, student_id, success):
        """عند اكتمال الحفظ التلقائي لطالب"""
        if success:
            # تحديث الإحصائيات دون إظهار رسالة لتجنب التشتيت
            self.update_stats()
            self.update_ui_state()
        else:
            self.show_warning(f"فشل الحفظ التلقائي للطالب {student_id}")    

    def show_loading(self, message):
        """عرض حالة التحميل"""
        self.loading_label.setText(message)
        self.loading_label.setVisible(True)

    def hide_loading(self):
        """إخفاء حالة التحميل"""
        self.loading_label.setVisible(False)

    def show_success(self, message):
        """عرض رسالة نجاح"""
        InfoBar.success(
            title="نجاح",
            content=message,
            orient=Qt.Horizontal,
            isClosable=True,
            position=InfoBarPosition.TOP,
            duration=2000,
            parent=self
        )

    def show_error(self, message):
        """عرض رسالة خطأ"""
        InfoBar.error(
            title="خطأ",
            content=message,
            orient=Qt.Horizontal,
            isClosable=True,
            position=InfoBarPosition.TOP,
            duration=3000,
            parent=self
        )

    def show_warning(self, message):
        """عرض رسالة تحذير"""
        InfoBar.warning(
            title="تحذير",
            content=message,
            orient=Qt.Horizontal,
            isClosable=True,
            position=InfoBarPosition.TOP,
            duration=3000,
            parent=self
        )

    def show_info(self, message):
        """عرض رسالة معلومات"""
        InfoBar.info(
            title="معلومة",
            content=message,
            orient=Qt.Horizontal,
            isClosable=True,
            position=InfoBarPosition.TOP,
            duration=3000,
            parent=self
        )