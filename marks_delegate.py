import json
from PySide6.QtCore import Qt, QTimer, Signal, QObject
from PySide6.QtWidgets import QStyledItemDelegate, QLineEdit, QApplication, QMessageBox
from PySide6.QtGui import QDoubleValidator, QIntValidator, QKeyEvent
from qfluentwidgets import InfoBar, InfoBarPosition

class MarksItemDelegate(QStyledItemDelegate):
    """Delegate مخصص لإدخال الدرجات مع التحقق والانتقال التلقائي"""
    
    markChanged = Signal(int, int, str)  # row, col, value
    saveRequested = Signal(int)  # student_id
    moveToNextRequested = Signal(int, int)  # current_row, current_col
    
    def __init__(self, parent=None, allow_decimal=False, distribution_items=None):
        super().__init__(parent)
        self.editors = {}
        self.allow_decimal = allow_decimal
        self.distribution_items = distribution_items or []
        self.current_editor = None
        
    def createEditor(self, parent, option, index):
        """إنشاء محرر فقط عندما يحتاج المستخدم للتعديل"""
        if index.isValid() and index.column() >= 2:
            row = index.row()
            col = index.column()
            
            # الحصول على بيانات النموذج
            model = index.model()
            max_mark = 100.0  # قيمة افتراضية
            
            # حساب max_mark من distribution_items مع التحقق من الحدود
            if self.distribution_items:
                item_idx = col - 2
                if 0 <= item_idx < len(self.distribution_items):
                    max_mark = float(self.distribution_items[item_idx][3])
            
            # إنشاء المحرر
            editor = QLineEdit(parent)
            editor.setObjectName(f"editor_{row}_{col}")
            
            # إعداد Validator المناسب
            if self.allow_decimal:
                validator = QDoubleValidator(0.0, max_mark, 2)
                validator.setNotation(QDoubleValidator.StandardNotation)
                editor.setValidator(validator)
            else:
                editor.setValidator(QIntValidator(0, int(max_mark)))
            
            # إعداد خصائص المحرر
            editor.setAlignment(Qt.AlignCenter)
            editor.setPlaceholderText(f"0-{int(max_mark)}")
            editor.setMaximumWidth(80)
            editor.setMinimumWidth(60)
            editor.setFrame(False)
            
            # تخزين المرجع
            self.editors[(row, col)] = editor
            self.current_editor = editor
            
            # ربط إشارة destroyed لحذف المحرر من القاموس
            editor.destroyed.connect(lambda: self.on_editor_destroyed(row, col))
            
            # ربط الإشارات
            editor.editingFinished.connect(lambda: self.on_editing_finished(editor, index))
            editor.returnPressed.connect(lambda: self.on_return_pressed(editor, index))
            
            # تركيز وإختيار النص
            QTimer.singleShot(10, lambda e=editor: self.focus_and_select(e))
            
            return editor
        
        return super().createEditor(parent, option, index)
    
    def on_editor_destroyed(self, row, col):
        """عند تدمير المحرر"""
        key = (row, col)
        if key in self.editors:
            del self.editors[key]
    
    def focus_and_select(self, editor):
        """تركيز وإختيار النص في المحرر"""
        if editor and self.is_widget_alive(editor):
            try:
                editor.setFocus()
                editor.selectAll()
            except RuntimeError:
                pass  # تجاهل إذا تم حذف المحرر بالفعل
    
    def setEditorData(self, editor, index):
        """تعيين البيانات في المحرر"""
        if isinstance(editor, QLineEdit) and self.is_widget_alive(editor):
            value = index.model().data(index, Qt.DisplayRole)
            editor.setText(str(value) if value not in [None, ""] else "")
            editor.selectAll()
    
    def setModelData(self, editor, model, index):
        """حفظ البيانات عند الانتهاء من التحرير"""
        # التحقق مما إذا كان المحرر لا يزال نشطًا
        if not self.is_widget_alive(editor):
            return
        
        if isinstance(editor, QLineEdit):
            text = editor.text().strip()
            row = index.row()
            col = index.column()
            
            if text:
                try:
                    # التحقق مما إذا كانت distribution_items متاحة
                    if not self.distribution_items or col - 2 < 0 or col - 2 >= len(self.distribution_items):
                        self.show_warning("بيانات التوزيع غير متوفرة")
                        return
                    
                    # الحصول على القيمة القصوى مع التحقق من الحدود
                    max_val_str = self.distribution_items[col-2][3]
                    
                    # التحقق من صحة المدخلات
                    if self.allow_decimal:
                        value = float(text)
                        max_val = float(max_val_str)
                        if value < 0 or value > max_val:
                            self.show_warning(f"القيمة يجب أن تكون بين 0 و {max_val}")
                            return
                    else:
                        value = int(float(text))  # تحويل إلى عدد صحيح
                        max_val = int(float(max_val_str))
                        if value < 0 or value > max_val:
                            self.show_warning(f"القيمة يجب أن تكون بين 0 و {max_val}")
                            return
                    
                    # حفظ القيمة في النموذج
                    model.setData(index, str(value), Qt.EditRole)
                    
                    # إرسال إشارة التغيير
                    self.markChanged.emit(row, col, str(value))
                    
                    # التحقق من اكتمال الإدخال والانتقال
                    self.check_and_move_next(index)
                    
                except ValueError as e:
                    self.show_warning(f"قيمة غير صالحة: {str(e)}")
                    if self.is_widget_alive(editor):
                        try:
                            editor.setText("")
                            editor.setFocus()
                        except RuntimeError:
                            pass
                except IndexError as e:
                    self.show_warning(f"خطأ في فهرسة البيانات: {str(e)}")
            else:
                # إذا كان الحقل فارغاً، ضبط قيمة 0
                model.setData(index, "0", Qt.EditRole)
                self.markChanged.emit(row, col, "0")
            
            # تنظيف المحرر من الذاكرة
            key = (row, col)
            if key in self.editors:
                del self.editors[key]
                self.current_editor = None
    
    def on_editing_finished(self, editor, index):
        """عند انتهاء التحرير"""
        # التحقق مما إذا كان المحرر لا يزال نشطًا
        if not self.is_widget_alive(editor):
            return
            
        if editor and editor.isVisible():
            self.setModelData(editor, index.model(), index)
    
    def on_return_pressed(self, editor, index):
        """عند الضغط على Enter"""
        # استخدام lambda آمنة للتحقق مما إذا كان المحرر لا يزال موجودًا
        def safe_set_model_data():
            if self.is_widget_alive(editor):
                self.setModelData(editor, index.model(), index)
        
        QTimer.singleShot(10, safe_set_model_data)
    
    def check_and_move_next(self, current_index):
        """التحقق من اكتمال الإدخال والانتقال للخلية التالية"""
        model = current_index.model()
        row = current_index.row()
        col = current_index.column()
        
        # إذا كانت هذه خلية درجات (وليست المجموع أو التقدير)
        num_distribution_items = len(self.distribution_items) if self.distribution_items else 0
        
        if col >= 2 and col < 2 + num_distribution_items - 1:
            # الانتقال للخلية التالية في نفس الصف
            next_col = col + 1
            next_index = model.index(row, next_col)
            
            if next_index.isValid():
                QTimer.singleShot(50, lambda: self.request_edit(next_index))
                return
        elif col == 2 + num_distribution_items - 1:
            # إذا كانت آخر خلية درجات في الصف، انتقل للصف التالي
            next_row = row + 1
            if next_row < model.rowCount():
                next_index = model.index(next_row, 2)  # أول خلية درجات في الصف التالي
                QTimer.singleShot(50, lambda: self.request_edit(next_index))
                
                # طلب حفظ تلقائي للطالب الحالي
                if hasattr(model, 'get_student_id_at_row'):
                    student_id = model.get_student_id_at_row(row)
                    if student_id:
                        QTimer.singleShot(100, lambda: self.saveRequested.emit(student_id))
            else:
                # إذا كان آخر صف، طلب حفظ لجميع التغييرات
                self.show_info("تم الوصول لنهاية الجدول")
    
    def request_edit(self, index):
        """طلب فتح محرر للخلية المحددة"""
        if self.parent():
            view = self.parent()
            if hasattr(view, 'edit'):
                view.edit(index)
                # التركيز على المحرر الجديد
                editor = view.findChild(QLineEdit)
                if editor:
                    editor.setFocus()
                    editor.selectAll()
    
    def show_warning(self, message):
        """عرض رسالة تحذير"""
        if self.parent():
            InfoBar.warning(
                title="تحذير",
                content=message,
                orient=Qt.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self.parent()
            )
    
    def show_info(self, message):
        """عرض رسالة معلومات"""
        if self.parent():
            InfoBar.info(
                title="معلومة",
                content=message,
                orient=Qt.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self.parent()
            )
    
    def destroyEditor(self, editor, index):
        """تدمير المحرر عند الانتهاء"""
        key = (index.row(), index.column())
        if key in self.editors:
            try:
                del self.editors[key]
            except KeyError:
                pass
        super().destroyEditor(editor, index)
    
    def is_widget_alive(self, widget):
        """تحقق مما إذا كان الـ widget لا يزال نشطًا"""
        try:
            # محاولة الوصول إلى خاصية للتحقق من أن الكائن C++ لا يزال موجودًا
            widget.objectName()
            return True
        except RuntimeError:
            return False