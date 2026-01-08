from PySide6.QtWidgets import QHBoxLayout, QComboBox, QVBoxLayout, QWidget, QSizePolicy
from qfluentwidgets import (ElevatedCardWidget, StrongBodyLabel, 
                           SearchLineEdit, CardWidget, BodyLabel)

class MarksFiltersManager:
    
    def __init__(self, parent):
        self.parent = parent
        self.setup_filters()
        
    def setup_filters(self):
        """تهيئة عناصر الفلاتر"""
        # للحفاظ على التناسق مع تصميم Fluent، يفضل استخدام ComboBox من qfluentwidgets
        # لكن سنبقي على QComboBox كما في مثالك لتجنب خطأ استيراد
        self.department_filter = QComboBox()
        self.class_filter = QComboBox()
        self.section_filter = QComboBox()
        self.exam_filter = QComboBox()
        self.subject_filter = QComboBox()
        # 🆕 الفلتر الجديد: حالة الدرجات
        self.marks_status_filter = QComboBox()
        self.search_input = SearchLineEdit()

        self._fill_marks_status_filter()

    def _fill_marks_status_filter(self):
        """ملء قائمة حالة الدرجات"""
        self.marks_status_filter.addItem("عرض جميع الطلاب", "all")
        self.marks_status_filter.addItem("طلاب لديهم درجات", "has_marks")
        self.marks_status_filter.addItem("طلاب بدون أي درجات", "no_marks")
        self.marks_status_filter.addItem("طلاب لديهم نقص في الدرجات", "mixed")    

    def _create_field_container(self, label_text, widget, width):
        """
        إنشاء حاوية عمودية تحتوي على (العنوان في الأعلى) و (الأداة في الأسفل)
        """
        container = QWidget()
        layout = QVBoxLayout(container)
        
        # إزالة الهوامش الداخلية للحاوية لتحسين المسافات
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        
        # استخدام BodyLabel بتصميم Fluent الأنيق للعنوان
        label = BodyLabel(label_text.replace(":", ""), self.parent)
        label.setTextColor("#5c5c5c", "#a0a0a0") # لون رمادي داكن للعنوان
        
        # تحديد عرض الأدوات
        widget.setMinimumWidth(width)
        widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        
        layout.addWidget(label)
        layout.addWidget(widget)
        
        return container
        
    def setup_filters_single_row(self, main_layout):
        """إعداد حاوية الفلاتر بحيث تكون العناوين فوق القوائم المنسدلة والبحث في صف آخر"""
        filters_container = ElevatedCardWidget(self.parent)
        filters_layout = QVBoxLayout(filters_container)
        filters_layout.setContentsMargins(20, 20, 20, 20) # زيادة الهوامش قليلاً
        filters_layout.setSpacing(15)

        # 1. الصف الأول: الكمبوبوكسات
        combos_layout = QHBoxLayout()
        combos_layout.setSpacing(15) # زيادة المسافة بين أعمدة الفلاتر

        # تعريف الفلاتر مع عرض أدنى مناسب
        filters = [
            ("القسم:", self.department_filter, 160),
            ("الفصل:", self.class_filter, 160),
            ("الشعبة:", self.section_filter, 160),
            ("الامتحان:", self.exam_filter, 180),
            ("المادة:", self.subject_filter, 180),
            ("الحالة :", self.marks_status_filter, 180) # 🆕 الإضافة
        ]
        
        for label_text, combo, width in filters:
            # استخدام الدالة المساعدة لإنشاء تنسيق (عنوان فوق قائمة)
            field_container = self._create_field_container(label_text, combo, width)
            combos_layout.addWidget(field_container)

        combos_layout.addStretch() # لدفع الفلاتر لليمين
        filters_layout.addLayout(combos_layout)

        # 2. الصف الثاني: مربع البحث
        self.search_input.setPlaceholderText("ابحث عن طالب بالرقم أو الاسم...")
        self.search_input.setMaximumWidth(350)
        
        # وضع مربع البحث في تخطيط خاص لضبط محاذاته (مثلاً لليمين)
        search_layout = QHBoxLayout()
        search_layout.addWidget(self.search_input)
        search_layout.addStretch() # لدفع مربع البحث لليمين
        
        filters_layout.addLayout(search_layout)

        main_layout.addWidget(filters_container)

    def load_initial_data(self, db_manager, academic_year_id):
        """تحميل البيانات الأولية للفلاتر"""
        try:
            # تحميل الأقسام
            departments = db_manager.get_all_departments()
            self.department_filter.clear()
            self.department_filter.addItem("اختر القسم...", None)
            
            for dept in departments:
                id, dept_name_ar, is_active =dept
                if is_active:
                   self.department_filter.addItem(dept_name_ar, id)

            # تحميل الامتحانات
            exams = db_manager.get_all_exams_by_year_m(academic_year_id)
            self.exam_filter.clear()
            self.exam_filter.addItem("اختر الامتحان...", None)
            
            for exam in exams:
                exam_id, order_id, academic_year_id, exam_name, exam_type, result, status = exam
                if status:
                    self.exam_filter.addItem(exam_name, exam_id)

            # إعداد الفلاتر الأخرى
            self.class_filter.addItem("اختر القسم أولاً...", None)
            self.section_filter.addItem("اختر الفصل أولاً...", None)
            self.subject_filter.addItem("اختر الفصل أولاً...", None)

        except Exception as e:
            self.parent.show_error(f"خطأ في تحميل البيانات الأولية: {str(e)}")

    def load_classes_for_department(self, department_id, db_manager):
        """تحميل الفصول للقسم المحدد"""
        try:
            classes = db_manager.get_classes_by_department(department_id)
            self.class_filter.clear()
            self.class_filter.addItem("اختر الفصل...", None)
            
            for class_data in classes:
                id, name_ar, level, order, dept_name, is_active = class_data
                if is_active:
                    self.class_filter.addItem(f"{name_ar}", id)
                    
        except Exception as e:
            self.parent.show_error(f"خطأ في تحميل الفصول: {str(e)}")

    def load_sections_for_class(self, class_id, db_manager, academic_year_id):
        """تحميل الشعب للفصل المحدد"""
        try:
            sections = db_manager.get_class_sections(class_id, academic_year_id)
            self.section_filter.clear()
            self.section_filter.addItem("الكل", None)
            
            for section in sections:
                section_id, section_name_ar, gender, capacity, current_students, is_active, department_name = section
                if is_active:
                    self.section_filter.addItem(section_name_ar, section_id)
                    
        except Exception as e:
            self.parent.show_error(f"خطأ في تحميل الشعب: {str(e)}")

    def load_subjects_for_class(self, class_id, db_manager):
        """تحميل المواد الإلزامية للفصل المحدد"""
        try:
            subjects = db_manager.get_class_subjects(class_id)
            self.subject_filter.clear()
            self.subject_filter.addItem("اختر المادة...", None)
            
            for subject in subjects:
                cs_id, subject_id, subject_code, subject_name_ar, is_mandatory = subject
                if is_mandatory:  # فقط المواد الإلزامية
                    self.subject_filter.addItem(subject_name_ar, subject_id)
                        
        except Exception as e:
            self.parent.show_error(f"خطأ في تحميل المواد: {str(e)}")


    def clear_secondary_filters(self):
        """مسح الفلاتر الثانوية"""
        self.class_filter.clear()
        self.class_filter.addItem("اختر القسم أولاً...", None)
        self.clear_section_subject_filters()

    def clear_section_subject_filters(self):
        """مسح فلاتر الشعبة والمادة"""
        self.section_filter.clear()
        self.section_filter.addItem("اختر الفصل أولاً...", None)
        self.subject_filter.clear()
        self.subject_filter.addItem("اختر الفصل أولاً...", None)