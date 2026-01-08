from PySide6.QtCore import QObject, Signal

class MarksDataWorker(QObject):
    finished = Signal(list)
    error = Signal(str)

    def __init__(self, db_manager, current_filters, academic_year_id):
        super().__init__()
        self.db_manager = db_manager
        self.current_filters = current_filters
        self.academic_year_id = academic_year_id

    def load_students(self):
        """تحميل الطلاب في الخلفية"""
        try:
            class_id = self.current_filters['class_id']
            section_id = self.current_filters['section_id']
            subject_id = self.current_filters['subject_id']
            exam_id= self.current_filters['exam_id']
            marks_filter_value = self.current_filters['marks_status_filter']
            
            # جلب الطلاب
            students = self.db_manager.get_students_by_class_sectionxx(self.academic_year_id,class_id,section_id,exam_id,subject_id,marks_filter=marks_filter_value)
            
            # تصفية الطلاب حسب الفصل والشعبة
            filtered_students = []
            for student in students:
                (student_id, name, roll_no, gender, dept_name, class_name, section_name, 
         group_name, status, mobile, dept_id, stud_class_id, sect_id, 
         total_obtained_mark, marks_data) = student
                
                if stud_class_id != class_id:
                    continue
                    
                if section_id and sect_id != section_id:
                    continue
                
                filtered_students.append(student)
            
            self.finished.emit(filtered_students)
            
        except Exception as e:
            self.error.emit(str(e))