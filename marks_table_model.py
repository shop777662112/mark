import json
from PySide6.QtCore import Qt, QAbstractTableModel, QModelIndex, Signal, QObject
from PySide6.QtGui import QColor

class MarksTableModel(QAbstractTableModel):
    """نموذج البيانات للجدول مع دعم التحرير والحسابات"""
    
    dataChangedSignal = Signal(int, dict)  # student_id, marks_data
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_ref = parent
        self.students_data = []
        self.distribution_items = []
        self.headers = []
        self.marks_data = {}  # تخزين الدرجات: {(row, col): value}
        self.student_ids = []  # ربط الصفوف بمعرفات الطلاب
        self.allow_decimal = False
        
        # ألوان التقديرات
        self.grade_colors = {
            'ممتاز': QColor(34, 139, 34),      # أخضر داكن
            'جيد جداً': QColor(50, 205, 50),   # أخضر فاتح
            'جيد': QColor(144, 238, 144),      # أخضر فاتح جداً
            'مقبول': QColor(255, 255, 0),      # أصفر
            'ضعيف': QColor(255, 99, 71),       # أحمر
            'راسب': QColor(255, 0, 0),         # أحمر داكن
        }
        
        # ألوان الحالات
        self.status_colors = {
            'ناجح': QColor(144, 238, 144),     # أخضر فاتح
            'راسب': QColor(255, 182, 193),     # وردي فاتح
        }
    
    def set_data(self, students_data, distribution_items, allow_decimal=False):
        """تعيين البيانات للنموذج"""
        self.beginResetModel()
        
        self.students_data = students_data
        self.distribution_items = distribution_items
        self.allow_decimal = allow_decimal
        self.marks_data.clear()
        self.student_ids.clear()
        
        # تحديث العناوين
        self.update_headers()
        
        # تعيين معرفات الطلاب
        for i, student in enumerate(students_data):
            if student and len(student) > 0:
                self.student_ids.append(student[0])  # student_id
        
        self.endResetModel()
    
    def update_headers(self):
        """تحديث العناوين"""
        self.headers = ["الرقم الأكاديمي", "اسم الطالب"]
        
        # إضافة أعمدة بنود التقييم
        for item in self.distribution_items:
            if len(item) > 3:
                item_name = item[2]
                item_grade = item[3]
                self.headers.append(f"{item_name}\n({item_grade})")
        
        # إضافة أعمدة النتائج
        self.headers.extend(["الإجمالي", "النسبة%", "التقدير", "الحالة"])
    
    def rowCount(self, parent=QModelIndex()):
        return len(self.students_data)
    
    def columnCount(self, parent=QModelIndex()):
        return len(self.headers)
    
    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole:
            if orientation == Qt.Horizontal:
                if section < len(self.headers):
                    return self.headers[section]
            elif orientation == Qt.Vertical:
                return str(section + 1)
        return None
    
    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or index.row() >= len(self.students_data):
            return None
        
        row = index.row()
        col = index.column()
        student_data = self.students_data[row]
        
        if role == Qt.DisplayRole:
            return self.get_display_data(row, col)
        
        elif role == Qt.EditRole:
            if col >= 2 and col < 2 + len(self.distribution_items):
                return self.marks_data.get((row, col), "0")
            return None
        
        elif role == Qt.TextAlignmentRole:
            return Qt.AlignCenter
        
        elif role == Qt.BackgroundRole:
            return self.get_background_color(row, col)
        
        elif role == Qt.ForegroundRole:
            if col >= self.columnCount() - 4:
                return QColor(0, 0, 0)  # أسود للنتائج
        
        elif role == Qt.UserRole + 1:  # student_id
            if row < len(self.student_ids):
                return self.student_ids[row]
        
        elif role == Qt.UserRole + 2:  # max_mark للعمود
            if col >= 2 and col < 2 + len(self.distribution_items):
                item_idx = col - 2
                if item_idx < len(self.distribution_items):
                    return float(self.distribution_items[item_idx][3])
        
        elif role == Qt.UserRole + 3:  # item_name
            if col >= 2 and col < 2 + len(self.distribution_items):
                item_idx = col - 2
                if item_idx < len(self.distribution_items):
                    return self.distribution_items[item_idx][2]
        
        return None
    
    def get_display_data(self, row, col):
        """الحصول على البيانات للعرض"""
        student_data = self.students_data[row]
        
        if col == 0:  # الرقم الأكاديمي
            return student_data[2] if len(student_data) > 2 else ""
        
        elif col == 1:  # اسم الطالب
            return student_data[1] if len(student_data) > 1 else ""
        
        elif col >= 2 and col < 2 + len(self.distribution_items):
            # الدرجات
            value = self.marks_data.get((row, col), "0")
            if value == "0" or value == "":
                return ""
            try:
                if self.allow_decimal:
                    return f"{float(value):.1f}"
                else:
                    return str(int(float(value)))
            except:
                return value
        
        elif col == 2 + len(self.distribution_items):  # الإجمالي
            return self.calculate_total(row)
        
        elif col == 3 + len(self.distribution_items):  # النسبة المئوية
            return self.calculate_percentage(row)
        
        elif col == 4 + len(self.distribution_items):  # التقدير
            return self.calculate_grade(row)
        
        elif col == 5 + len(self.distribution_items):  # الحالة
            return self.calculate_status(row)
        
        return None
    
    def get_background_color(self, row, col):
        """الحصول على لون الخلفية"""
        # تمييز الصفوف التي بها تغييرات
        student_id = self.get_student_id_at_row(row)
        if student_id and hasattr(self.parent_ref, 'pending_changes'):
            if student_id in self.parent_ref.pending_changes:
                if col < 2 + len(self.distribution_items):
                    return QColor(255, 255, 200)  # أصفر فاتح
        
        # ألوان النتائج
        if col == 4 + len(self.distribution_items):  # عمود التقدير
            grade = self.calculate_grade(row)
            if grade in self.grade_colors:
                return self.grade_colors[grade]
        
        elif col == 5 + len(self.distribution_items):  # عمود الحالة
            status = self.calculate_status(row)
            if status in self.status_colors:
                return self.status_colors[status]
        
        return None
    
    def setData(self, index, value, role=Qt.EditRole):
        if role == Qt.EditRole and index.isValid():
            row = index.row()
            col = index.column()
            
            if col >= 2 and col < 2 + len(self.distribution_items):
                # التحقق من القيمة
                if not self.validate_mark(value, col):
                    return False
                
                # حفظ القيمة القديمة للمقارنة
                old_value = self.marks_data.get((row, col), "0")
                
                # حفظ القيمة الجديدة
                self.marks_data[(row, col)] = str(value)
                
                # تحديث الصف
                self.update_row_calculations(row)
                
                # إرسال إشارة التغيير
                student_id = self.get_student_id_at_row(row)
                if student_id:
                    marks_data = self.get_student_marks_data(row)
                    self.dataChangedSignal.emit(student_id, marks_data)
                
                return True
        
        return False
    
    def validate_mark(self, value, col):
        """التحقق من صحة الدرجة"""
        if not value or value == "":
            return True
        
        try:
            # الحصول على الحد الأقصى للعمود
            item_idx = col - 2
            if item_idx < len(self.distribution_items):
                max_mark = float(self.distribution_items[item_idx][3])
                
                # التحقق من القيمة
                if self.allow_decimal:
                    num_value = float(value)
                    return 0 <= num_value <= max_mark
                else:
                    num_value = int(float(value))
                    return 0 <= num_value <= int(max_mark)
        except:
            return False
        return True
    
    def update_row_calculations(self, row):
        """تحديث حسابات الصف"""
        # تحديث أعمدة النتائج
        total_col = 2 + len(self.distribution_items)
        percentage_col = total_col + 1
        grade_col = percentage_col + 1
        status_col = grade_col + 1
        
        # إشعار النموذج بتحديث البيانات
        top_left = self.index(row, total_col)
        bottom_right = self.index(row, status_col)
        self.dataChanged.emit(top_left, bottom_right, [Qt.DisplayRole, Qt.BackgroundRole])
    
    def calculate_total(self, row):
        """حساب الإجمالي لصف محدد"""
        total = 0.0
        for col in range(2, 2 + len(self.distribution_items)):
            value = self.marks_data.get((row, col), "0")
            try:
                if self.allow_decimal:
                    total += float(value) if value else 0.0
                else:
                    total += int(float(value)) if value else 0
            except:
                pass
        
        if self.allow_decimal:
            return f"{total:.1f}"
        else:
            return f"{int(total)}"
    
    def calculate_percentage(self, row):
        """حساب النسبة المئوية"""
        # حساب مجموع الدرجات القصوى
        total_max = 0.0
        for item in self.distribution_items:
            if len(item) > 3:
                total_max += float(item[3])
        
        if total_max == 0:
            return "0.0%"
        
        # حساب الإجمالي المتحصل عليه
        total_text = self.calculate_total(row)
        try:
            total = float(total_text) if self.allow_decimal else int(float(total_text))
            percentage = (total / total_max) * 100
            return f"{percentage:.1f}%"
        except:
            return "0.0%"
    
    def calculate_grade(self, row):
        """حساب التقدير"""
        if not self.parent_ref or not hasattr(self.parent_ref, 'db_manager'):
            return "غير محدد"
        
        try:
            percentage_text = self.calculate_percentage(row)
            percentage = float(percentage_text.replace('%', ''))
            
            grade_info = self.parent_ref.db_manager.get_grade_by_score(percentage)
            return grade_info.get('name', 'غير محدد')
        except:
            return "غير محدد"
    
    def calculate_status(self, row):
        """حساب الحالة"""
        if not self.parent_ref or not hasattr(self.parent_ref, 'db_manager'):
            return "غير محدد"
        
        try:
            passing_grade = 50.0  # قيمة افتراضية
            
            # الحصول على درجة النجاح من التوزيع
            if hasattr(self.parent_ref, 'current_distribution_id') and self.parent_ref.current_distribution_id:
                distribution = self.parent_ref.db_manager.get_grade_distribution_by_id(
                    self.parent_ref.current_distribution_id
                )
                if distribution and len(distribution) > 4:
                    passing_grade = float(distribution[4])
            
            # حساب الإجمالي
            total_text = self.calculate_total(row)
            try:
                total = float(total_text)
                return "ناجح" if total >= passing_grade else "راسب"
            except:
                return "غير محدد"
        except:
            return "غير محدد"
    
    def get_student_id_at_row(self, row):
        """الحصول على معرف الطالب للصف المحدد"""
        if row < len(self.student_ids):
            return self.student_ids[row]
        return None
    
    def get_student_marks_data(self, row):
        """الحصول على بيانات درجات الطالب للصف المحدد"""
        marks_data = {}
        for col in range(2, 2 + len(self.distribution_items)):
            item_idx = col - 2
            if item_idx < len(self.distribution_items):
                item_name = self.distribution_items[item_idx][2]
                value = self.marks_data.get((row, col), "0")
                marks_data[item_name] = value
        return marks_data
    
    def set_student_marks_data(self, row, marks_data):
        """تعيين بيانات درجات الطالب للصف المحدد"""
        if not marks_data:
            return
        
        for col in range(2, 2 + len(self.distribution_items)):
            item_idx = col - 2
            if item_idx < len(self.distribution_items):
                item_name = self.distribution_items[item_idx][2]
                if item_name in marks_data:
                    value = marks_data[item_name]
                    if self.validate_mark(value, col):
                        self.marks_data[(row, col)] = str(value)
        
        self.update_row_calculations(row)
    
    def flags(self, index):
        flags = super().flags(index)
        
        # السماح بالتحرير فقط لخلايا الدرجات
        if index.column() >= 2 and index.column() < 2 + len(self.distribution_items):
            flags |= Qt.ItemIsEditable
        
        return flags
    
    def get_total_students(self):
        """الحصول على إجمالي عدد الطلاب"""
        return len(self.students_data)
    
    def get_students_with_changes(self):
        """الحصول على الطلاب الذين لديهم تغييرات"""
        changed_students = {}
        for row in range(self.rowCount()):
            student_id = self.get_student_id_at_row(row)
            if student_id and hasattr(self.parent_ref, 'pending_changes'):
                if student_id in self.parent_ref.pending_changes:
                    changed_students[student_id] = self.get_student_marks_data(row)
        return changed_students
    
    def clear_changes(self):
        """مسح جميع التغييرات"""
        self.marks_data.clear()
        if self.rowCount() > 0:
            top_left = self.index(0, 0)
            bottom_right = self.index(self.rowCount() - 1, self.columnCount() - 1)
            self.dataChanged.emit(top_left, bottom_right)