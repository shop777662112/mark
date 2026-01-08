import json
from PySide6.QtWidgets import QMessageBox, QApplication
from qfluentwidgets import MessageBox, InfoBar, InfoBarPosition
from PySide6.QtCore import Qt

class MarksSaveManager:
    def __init__(self, parent):
        self.parent = parent

    def handle_mark_change(self, value, line_edit, pending_changes):
        """معالجة تغيير الدرجة"""
        if not line_edit:
            return

        if not self.parent.permissions_manager.can_edit('marks'):
            self.parent.show_warning("ليس لديك صلاحية تعديل الدرجات")
            original_value = line_edit.property("original_value")
            line_edit.blockSignals(True)
            line_edit.setText(original_value)
            line_edit.blockSignals(False)
            return

        student_id = line_edit.property("student_id")
        item_name = line_edit.property("item_name")
        max_mark = line_edit.property("max_mark")
        original_value = line_edit.property("original_value")
        
        # التحقق من المدى
        if value > max_mark:
            QApplication.beep()
            QMessageBox.warning(
                self.parent, 
                "تجاوز الحد المسموح", 
                f"الدرجة المدخلة ({value}) تتجاوز الدرجة العظمى لهذا البند ({max_mark})!",
                QMessageBox.StandardButton.Ok
            )
            line_edit.blockSignals(True)
            line_edit.setText(original_value)
            line_edit.blockSignals(False)
            line_edit.setFocus()
            line_edit.selectAll()
            return
        
        # تسجيل التغيير
        if student_id not in pending_changes:
            pending_changes[student_id] = {}
        
        pending_changes[student_id][item_name] = {
            'max': max_mark,
            'obtained': value
        }
        
        self.parent.update_ui_state()

    def save_marks(self, pending_changes, current_filters):
        """حفظ التغييرات"""
        if not pending_changes:
            self.parent.show_warning("لا توجد تغييرات لحفظها")
            return

        count = len(pending_changes)
        dialog = MessageBox(
            "تأكيد حفظ الدرجات",
            f"سيتم حفظ درجات {count} طالب. هل أنت متأكد؟",
            self.parent
        )
        dialog.yesButton.setText("نعم، حفظ")
        dialog.cancelButton.setText("إلغاء")

        if dialog.exec():
            self._save_marks_internal(pending_changes, current_filters)

    def _save_marks_internal(self, pending_changes, current_filters):
        """المنطق الداخلي لحفظ الدرجات"""
        count = len(pending_changes)
        self.parent.show_loading(f"جاري حفظ درجات {count} طالب...")
        
        try:
            exam_id = current_filters['exam_id']
            subject_id = current_filters['subject_id']
            
            success_count = 0
            errors = []
            
            for student_id, changes in pending_changes.items():
                try:
                    # جلب الدرجات الموجودة
                    existing_marks_simple = self.parent.table_manager.get_existing_marks(
                        student_id, current_filters, self.parent.db_manager
                    )
                    
                    # بناء البيانات الكاملة الجديدة
                    complete_marks_data = {}
                    
                    for item in self.parent.distribution_items:
                        item_name = item[2]
                        max_mark = float(item[3])
                        
                        if item_name in changes:
                            complete_marks_data[item_name] = changes[item_name]
                        elif item_name in existing_marks_simple:
                            complete_marks_data[item_name] = {
                                'max': max_mark,
                                'obtained': float(existing_marks_simple[item_name])
                            }
                        else:
                            complete_marks_data[item_name] = {
                                'max': max_mark,
                                'obtained': 0.0
                            }

                    # إرسال البيانات للحفظ
                    success = self.parent.db_manager.save_exam_results(
                        exam_id=exam_id,
                        student_id=student_id,
                        subject_id=subject_id,
                        marks_data=complete_marks_data,
                        exam_result_data=self.parent.exam_result_data,
                        user_id=self.parent.user_id,
                        academic_year_id=self.parent.academic_year_id
                    )
                    
                    if success:
                        success_count += 1
                    else:
                        errors.append(f"الطالب {student_id}")
                except Exception as e:
                    errors.append(f"الطالب {student_id}: {str(e)}")
            
            self.parent.hide_loading()
            
            if success_count == count:
                self.parent.show_success(f"تم حفظ درجات {success_count} طالب بنجاح")
                pending_changes.clear()
                self.parent.update_ui_state()
                self.parent.data_updated.emit()
                self.parent.refresh_data()
            else:
                success_msg = f"تم حفظ {success_count} من أصل {count} طالب"
                if errors:
                    success_msg += f"\nالأخطاء: {', '.join(errors[:3])}"
                self.parent.show_warning(success_msg)

        except Exception as e:
            self.parent.hide_loading()
            self.parent.show_error(f"حدث خطأ فادح أثناء الحفظ: {str(e)}")


    def auto_save_student_marks(self, student_id, current_filters):
        """حفظ تلقائي لدرجات طالب عند الانتقال لسطر جديد"""
        if not self.parent.auto_save_enabled:
            return True  # تجاهل إذا كان الحفظ التلقائي معطل

        try:
            if not self.parent.permissions_manager.can_edit('marks'):
                return False

            exam_id = current_filters['exam_id']
            subject_id = current_filters['subject_id']
            
            # جلب التغييرات الخاصة بهذا الطالب فقط
            student_changes = self.parent.pending_changes.get(student_id, {})
            if not student_changes:
                return True  # لا توجد تغييرات لحفظها

            # جلب الدرجات الموجودة
            existing_marks_simple = self.parent.table_manager.get_existing_marks(
                student_id, current_filters, self.parent.db_manager
            )
            
            # بناء البيانات الكاملة الجديدة
            complete_marks_data = {}
            
            for item in self.parent.distribution_items:
                item_name = item[2]
                max_mark = float(item[3])
                
                if item_name in student_changes:
                    complete_marks_data[item_name] = student_changes[item_name]
                elif item_name in existing_marks_simple:
                    complete_marks_data[item_name] = {
                        'max': max_mark,
                        'obtained': float(existing_marks_simple[item_name])
                    }
                else:
                    complete_marks_data[item_name] = {
                        'max': max_mark,
                        'obtained': 0.0
                    }

            # حفظ البيانات
            success = self.parent.db_manager.save_exam_results(
                exam_id=exam_id,
                student_id=student_id,
                subject_id=subject_id,
                marks_data=complete_marks_data,
                exam_result_data=self.parent.exam_result_data,
                user_id=self.parent.user_id,
                academic_year_id=self.parent.academic_year_id
            )
            
            if success:
                # إزالة التغييرات المحفوظة من pending_changes
                if student_id in self.parent.pending_changes:
                    del self.parent.pending_changes[student_id]
                
                # تحديث القيمة الأصلية في جميع حقول هذا الطالب
                self.update_original_values(student_id)
                
                # إرسال إشارة النجاح
                self.parent.on_student_auto_saved(student_id, True)
                return True
            else:
                self.parent.on_student_auto_saved(student_id, False)
                return False
                
        except Exception as e:
            print(f"خطأ في الحفظ التلقائي للطالب {student_id}: {str(e)}")
            self.parent.on_student_auto_saved(student_id, False)
            return False

    def update_original_values(self, student_id):
        """تحديث القيم الأصلية في حقول الإدخال بعد الحفظ"""
        for row in range(self.parent.table_manager.table_widget.rowCount()):
            student_id_item = self.parent.table_manager.table_widget.item(row, 0)
            if not student_id_item:
                continue
                
            try:
                current_student_id = int(student_id_item.text())
                if current_student_id == student_id:
                    # تحديث جميع حقول هذا الطالب
                    for col in range(2, 2 + len(self.parent.distribution_items)):
                        line_edit = self.parent.table_manager.table_widget.cellWidget(row, col)
                        if line_edit:
                            current_value = line_edit.text()
                            line_edit.setProperty("original_value", current_value)
            except:
                continue        