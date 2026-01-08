import json
import pandas as pd
from datetime import datetime
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QVBoxLayout, QTableWidget, QTableWidgetItem, 
                              QHeaderView, QAbstractItemView, QFileDialog,
                              QMessageBox, QApplication)
from PySide6.QtGui import QIntValidator, QDoubleValidator, QColor
from qfluentwidgets import ElevatedCardWidget, InfoBar, InfoBarPosition

from .widgets.marks_line_edit import MarksLineEdit

class MarksTableManager:
    def __init__(self, parent):
        self.parent = parent
        self.table_widget = None
        self.table_container = None
        self.calculation_timer = QTimer()
        self.calculation_timer.setSingleShot(True)
        self.calculation_timer.timeout.connect(self.calculate_all_totals)

    def create_marks_table(self):
        """إنشاء وتجهيز جدول الدرجات"""
        self.table_container = ElevatedCardWidget(self.parent)
        card_layout = QVBoxLayout(self.table_container)
        card_layout.setContentsMargins(1, 1, 1, 1)

        self.table_widget = QTableWidget()
        self.table_widget.setLayoutDirection(Qt.RightToLeft)
        
        # إعداد الأعمدة الأساسية
        headers = ["الرقم الأكاديمي", "اسم الطالب"]
        
        self.table_widget.setColumnCount(len(headers))
        self.table_widget.setHorizontalHeaderLabels(headers)
        
        header = self.table_widget.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        
        header.setDefaultAlignment(Qt.AlignCenter | Qt.AlignVCenter)
        
        # إعدادات إضافية للجدول
        self.table_widget.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table_widget.setAlternatingRowColors(True)
        self.table_widget.verticalHeader().setDefaultSectionSize(50)

        card_layout.addWidget(self.table_widget)

    def populate_marks_table(self, students_data, distribution_items, current_filters, db_manager, allow_decimal_marks):
        """تعبئة جدول الدرجات"""
        self.table_widget.setRowCount(0)
        self.parent.pending_changes.clear()
        
        if not students_data:
            return

        # تحديث أعمدة الجدول حسب بنود التوزيع
        self.update_table_columns(distribution_items)
        
        for student_data in students_data:
            self.add_student_marks_row(student_data, distribution_items, current_filters, db_manager, allow_decimal_marks)

        self.parent.update_stats()
        self.parent.apply_filters()
        self.focus_first_input()

    def update_table_columns(self, distribution_items):
        """تحديث أعمدة الجدول حسب بنود التوزيع"""
        headers = ["الرقم الأكاديمي", "اسم الطالب"]
        
        # إضافة أعمدة البنود الديناميكية
        for item in distribution_items:
            item_name = item[2]
            item_grade = item[3]
            headers.append(f"{item_name}\n({item_grade})")
        
        # إضافة أعمدة الإجمالي والنتيجة
        headers.extend(["الإجمالي", "النسبة%", "التقدير", "الحالة"])
        
        self.table_widget.setColumnCount(len(headers))
        self.table_widget.setHorizontalHeaderLabels(headers)
        
        # ضبط أحجام الأعمدة
        header = self.table_widget.horizontalHeader()
        for i in range(len(headers)):
            if i < 2:
                header.setSectionResizeMode(i, QHeaderView.ResizeToContents)
            elif i < len(headers) - 4:
                header.setSectionResizeMode(i, QHeaderView.ResizeToContents)
            else:
                header.setSectionResizeMode(i, QHeaderView.ResizeToContents)

    def add_student_marks_row(self, student_data, distribution_items, current_filters, db_manager, allow_decimal_marks):
        """إضافة صف طالب مع درجات"""
        (student_id, name, roll_no, gender, group_name, dept_name, class_name, 
        section_name, status, mobile, dept_id, stud_class_id, sect_id, total_obtained_mark, marks_data) = student_data
        
        row_position = self.table_widget.rowCount()
        self.table_widget.insertRow(row_position)
        
        # المعلومات الأساسية
        self.table_widget.setItem(row_position, 0, 
            self.create_table_item(roll_no or "غير مسجل", Qt.AlignCenter))
        self.table_widget.setItem(row_position, 1,
            self.create_table_item(name, Qt.AlignCenter))
        
        # بنود التقييم
        marks_start_col = 2
        
        # جلب الدرجات الحالية
        existing_marks = self.get_existing_marks(student_id, current_filters, db_manager)
        
        for i, item in enumerate(distribution_items):
            item_id = item[0]
            item_name = item[2]
            max_mark = float(item[3])
            
            current_mark = existing_marks.get(item_name, 0)
            
            # إعداد الـ Validator المناسب
            line_edit = MarksLineEdit()
            if allow_decimal_marks:
                line_edit.setValidator(QDoubleValidator(0, max_mark, 2))
                mark_value = float(current_mark) if current_mark else 0.0
            else:
                line_edit.setValidator(QIntValidator(0, int(max_mark)))
                mark_value = int(round(float(current_mark))) if current_mark else 0
            
            line_edit.setAlignment(Qt.AlignCenter)
            line_edit.setText(str(mark_value))
            line_edit.setPlaceholderText(f"0-{int(max_mark)}")
            line_edit.setMaximumWidth(70)
            line_edit.setMinimumWidth(50)
            
            # تخزين البيانات
            line_edit.setProperty("student_id", student_id)
            line_edit.setProperty("item_name", item_name)
            line_edit.setProperty("max_mark", max_mark)
            line_edit.setProperty("original_value", str(mark_value))
            line_edit.setProperty("row", row_position)
            line_edit.setProperty("col", marks_start_col + i)
            line_edit.setProperty("allow_decimal", allow_decimal_marks)
            
            # ربط الإشارات
            line_edit.textChanged.connect(lambda text, le=line_edit: self.on_mark_changed_text(le))
            line_edit.returnPressed.connect(lambda le=line_edit: self.move_to_next_input(le))
            line_edit.focusNextRequested.connect(lambda le=line_edit: self.move_to_next_input(le))
            
            self.table_widget.setCellWidget(row_position, marks_start_col + i, line_edit)
        
        # حساب وعرض الإجماليات
        self.calculate_row_totals(row_position, distribution_items, db_manager)

    def get_existing_marks(self, student_id, current_filters, db_manager):
        """جلب الدرجات الحالية للطالب"""
        try:
            exam_id = current_filters['exam_id']
            subject_id = current_filters['subject_id']

            existing_marks_data = db_manager.get_student_exam_marks(student_id,exam_id, subject_id)
            
            
            
            if not existing_marks_data:
                return {}
                
            marks_data = existing_marks_data.get('marks_data', {})
            
            if isinstance(marks_data, str):
                try:
                    marks_data = json.loads(marks_data)
                except json.JSONDecodeError:
                    return {}
            
            # تحويل التنسيق
            result = {}
            if isinstance(marks_data, dict):
                for key, value in marks_data.items():
                    if isinstance(value, dict) and 'obtained' in value:
                        result[key] = value['obtained']
                    else:
                        result[key] = value
            
            return result
            
        except Exception as e:
            print(f"خطأ في جلب درجات الطالب: {e}")
            return {}

    def on_mark_changed_text(self, line_edit):
        """معالجة تغيير النص في حقل الإدخال"""
        text = line_edit.text().strip()
        if not text:
            return
            
        try:
            allow_decimal = line_edit.property("allow_decimal")
            if allow_decimal:
                value = float(text)
            else:
                value = int(text)
                
            self.parent.on_mark_changed(value, line_edit)
            
            # بدء timer لحساب الإجماليات
            self.calculation_timer.start(300)
            
            # الانتقال التلقائي
            if len(text) >= 2 and text.replace('.', '').isdigit():
                QTimer.singleShot(100, lambda: self.move_to_next_input(line_edit))
                
        except ValueError:
            pass

    def calculate_all_totals(self):
        """حساب جميع الإجماليات بعد التأخير"""
        distribution_items = self.parent.distribution_items
        db_manager = self.parent.db_manager
        
        for row in range(self.table_widget.rowCount()):
            self.calculate_row_totals(row, distribution_items, db_manager)
        
        # تصحيح الخطأ هنا: استدعاء الدالة من نفس الكلاس (self) وليس من الأب (parent)
        self.highlight_changed_rows() 
        
        # تحديث حالة الواجهة (هذه غالباً موجودة في الأب، لذا نتركها كما هي إذا كانت معرفة هناك)
        if hasattr(self.parent, 'update_ui_state'):
            self.parent.update_ui_state()

    def calculate_row_totals(self, row, distribution_items, db_manager):
        """حساب الإجماليات لصف محدد"""
        total_obtained = 0
        total_max = sum(float(item[3]) for item in distribution_items)
        
        # حساب المجموع من LineEdits
        for col in range(2, 2 + len(distribution_items)):
            line_edit = self.table_widget.cellWidget(row, col)
            if line_edit and line_edit.text().strip():
                try:
                    if line_edit.property("allow_decimal"):
                        total_obtained += float(line_edit.text())
                    else:
                        total_obtained += int(line_edit.text())
                except ValueError:
                    pass
        
        # تحديث خلايا الإجمالي
        total_col = 2 + len(distribution_items)
        percentage_col = total_col + 1
        grade_col = percentage_col + 1
        status_col = grade_col + 1
        
        # الإجمالي
        total_text = f"{total_obtained:.1f}" if self.parent.allow_decimal_marks else f"{int(total_obtained)}"
        self.table_widget.setItem(row, total_col,
            self.create_table_item(total_text, Qt.AlignCenter))
        
        # النسبة المئوية
        percentage = (total_obtained / total_max * 100) if total_max > 0 else 0
        self.table_widget.setItem(row, percentage_col,
            self.create_table_item(f"{percentage:.1f}%", Qt.AlignCenter))
        
        # التقدير
        grade_info = db_manager.get_grade_by_score(percentage)
        grade_text = grade_info.get('name', 'غير محدد')
        grade_color = self.get_grade_color(grade_text)
        grade_item = self.create_table_item(grade_text, Qt.AlignCenter)
        if grade_color:
            grade_item.setBackground(grade_color)
        self.table_widget.setItem(row, grade_col, grade_item)
        
        # الحالة
        passing_grade = self.get_passing_grade(db_manager)
        status_text = "ناجح" if total_obtained >= passing_grade else "راسب"
        status_color = QColor(144, 238, 144) if status_text == "ناجح" else QColor(255, 182, 193)
        status_item = self.create_table_item(status_text, Qt.AlignCenter)
        status_item.setBackground(status_color)
        self.table_widget.setItem(row, status_col, status_item)

    def get_passing_grade(self, db_manager):
        """الحصول على درجة النجاح"""
        try:
            if self.parent.current_distribution_id:
                distribution = db_manager.get_grade_distribution_by_id(self.parent.current_distribution_id)
                if distribution:
                    return float(distribution[4])
        except:
            pass
        return 50.0

    def get_grade_color(self, grade_name):
        """الحصول على لون التقدير"""
        colors = {
            'ممتاز': QColor(50, 205, 50),
            'جيد جداً': QColor(144, 238, 144),
            'جيد': QColor(173, 216, 230),
            'مقبول': QColor(255, 255, 0),
            'ضعيف': QColor(255, 99, 71)
        }
        return colors.get(grade_name, None)

    def move_to_next_input(self, current_line_edit):
        """الانتقال إلى الحقل التالي مع الحفظ التلقائي"""
        current_row = current_line_edit.property("row")
        current_col = current_line_edit.property("col")
        student_id = current_line_edit.property("student_id")
        
        distribution_cols_count = len(self.parent.distribution_items)
        
        next_col = current_col + 1
        next_row = current_row
        
        # إذا وصلنا لنهاية صف الطالب الحالي، قم بالحفظ التلقائي
        if next_col >= 2 + distribution_cols_count and next_row < self.table_widget.rowCount():
            if student_id and student_id in self.parent.pending_changes:
                success = self.parent.save_manager.auto_save_student_marks(
                    student_id, 
                    self.parent.current_filters
                )
                if not success:
                    self.parent.show_warning(f"فشل الحفظ التلقائي للطالب {student_id}")
            
            next_col = 2
            next_row = current_row + 1
        
        if next_row < self.table_widget.rowCount():
            next_widget = self.table_widget.cellWidget(next_row, next_col)
            if next_widget:
                next_widget.setFocus()
                next_widget.selectAll()
                
                next_index = self.table_widget.model().index(next_row, next_col)
                self.table_widget.scrollTo(next_index)
        else:
            if student_id and student_id in self.parent.pending_changes:
                success = self.parent.save_manager.auto_save_student_marks(
                    student_id, 
                    self.parent.current_filters
                )
                if success:
                    self.parent.show_success("تم الحفظ التلقائي للدرجات")
            
            InfoBar.info(
                title="اكتمل الإدخال",
                content="تم الوصول لنهاية الجدول .",
                orient=Qt.Horizontal,
                isClosable=True,
                position=InfoBarPosition.BOTTOM,
                duration=2500,
                parent=self.parent
            )
            
            if self.parent.save_btn.isEnabled():
                self.parent.save_btn.setFocus()

    def focus_first_input(self):
        """تركيز المؤشر على أول حقل إدخال"""
        if self.table_widget.rowCount() > 0 and len(self.parent.distribution_items) > 0:
            first_input_widget = self.table_widget.cellWidget(0, 2)
            if first_input_widget:
                first_input_widget.setFocus()

    def apply_filters(self, search_text):
        """تطبيق فلاتر البحث"""
        for row in range(self.table_widget.rowCount()):
            academic_item = self.table_widget.item(row, 0)
            name_item = self.table_widget.item(row, 1)
            
            matches = (
                not search_text or
                (academic_item and search_text in academic_item.text().lower()) or
                (name_item and search_text in name_item.text().lower())
            )
            
            self.table_widget.setRowHidden(row, not matches)

    def clear_table(self):
        """مسح الجدول"""
        self.table_widget.setRowCount(0)
        self.parent.pending_changes.clear()
        self.parent.students_data = []

    def highlight_changed_rows(self):
        """تمييز الصفوف التي تحتوي على تغييرات"""
        for row in range(self.table_widget.rowCount()):
            student_id_item = self.table_widget.item(row, 0)
            if not student_id_item:
                continue
                
            try:
                student_id = int(student_id_item.text())
                has_changes = student_id in self.parent.pending_changes
                
                color = QColor(255, 255, 200) if has_changes else QColor(255, 255, 255)
                for col in range(self.table_widget.columnCount()):
                    item = self.table_widget.item(row, col)
                    if item:
                        item.setBackground(color)
            except:
                continue

    def export_to_excel(self, current_filters, distribution_items, can_export):
        """تصدير البيانات إلى Excel"""
        if not can_export:
            self.parent.show_warning("ليس لديك صلاحية تصدير البيانات")
            return

        if self.table_widget.rowCount() == 0:
            self.parent.show_warning("لا توجد بيانات للتصدير")
            return

        try:
            exam_name = self.parent.filters_manager.exam_filter.currentText().replace(" ", "_")
            subject_name = self.parent.filters_manager.subject_filter.currentText().replace(" ", "_")
            filename = f"درجات_{exam_name}_{subject_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
            
            file_path, _ = QFileDialog.getSaveFileName(
                self.parent, "حفظ ملف Excel", filename, "Excel Files (*.xlsx)"
            )
            
            if not file_path:
                return

            self.parent.show_loading("جاري تصدير البيانات إلى Excel...")
            
            data = []
            headers = []
            
            for col in range(self.table_widget.columnCount()):
                headers.append(self.table_widget.horizontalHeaderItem(col).text())
            
            for row in range(self.table_widget.rowCount()):
                if self.table_widget.isRowHidden(row):
                    continue
                    
                row_data = []
                for col in range(self.table_widget.columnCount()):
                    if col >= 2 and col < 2 + len(distribution_items):
                        widget = self.table_widget.cellWidget(row, col)
                        if widget:
                            try:
                                if self.parent.allow_decimal_marks:
                                    row_data.append(float(widget.text()))
                                else:
                                    row_data.append(int(widget.text()))
                            except ValueError:
                                row_data.append(0)
                        else:
                            row_data.append("")
                    else:
                        item = self.table_widget.item(row, col)
                        row_data.append(item.text() if item else "")
                
                data.append(row_data)
            
            df = pd.DataFrame(data, columns=headers)
            df.to_excel(file_path, index=False, engine='openpyxl')
            
            self.parent.hide_loading()
            self.parent.show_success(f"تم التصدير بنجاح إلى: {file_path}")
            
        except Exception as e:
            self.parent.hide_loading()
            self.parent.show_error(f"حدث خطأ أثناء التصدير: {str(e)}")

    def create_table_item(self, text, alignment=Qt.AlignCenter):
        """إنشاء عنصر جدول"""
        item = QTableWidgetItem(str(text))
        item.setTextAlignment(alignment)
        return item