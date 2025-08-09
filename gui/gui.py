import sys
from PySide6.QtWidgets import (
    QWidget, QLabel, QPushButton, QListWidget,
    QHBoxLayout, QVBoxLayout, QFrame, QGraphicsDropShadowEffect,
    QMessageBox
)
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtCore import Qt, Signal

class CaptureGUI(QWidget):
    item_clicked = Signal(int)

    def __init__(self):
        super().__init__()
        self.setStyleSheet("background-color: #ffffff;") 
        self._init_ui()

    def _init_ui(self):
        main_title = QLabel("MÀN HÌNH THEO DÕI MÔ PHỎNG ĐƯỜNG NGẮM BÀI 1 SÚNG TIỂU LIÊN - PHÂN ĐOẠN 1")
        main_title.setAlignment(Qt.AlignCenter)
        main_title.setStyleSheet("color: black; font-weight: bold; font-size: 24px; padding: 10px;")

        self.result_list = QListWidget()
        self.result_list.setStyleSheet("""
            QListWidget { border: none; background-color: #f0f0f0; padding: 5px; border-radius: 8px; color: black; font-size: 14px; }
        """)
        self.result_list.itemClicked.connect(lambda item: self.item_clicked.emit(self.result_list.row(item)))

        btn_save = QPushButton("LƯU")
        btn_delete = QPushButton("XÓA")
        
        for btn in [btn_save, btn_delete]:
            btn.setStyleSheet("""
                QPushButton { background-color: #4CAF50; color: white; padding: 10px 20px; border: none; border-radius: 10px; font-weight: bold; font-size: 14px; }
                QPushButton:hover { background-color: #45a049; }
            """)
            btn.setCursor(Qt.PointingHandCursor)

        left_buttons_layout = QHBoxLayout()
        left_buttons_layout.addWidget(btn_save)
        left_buttons_layout.addWidget(btn_delete)

        left_frame_layout = QVBoxLayout() 
        left_frame_layout.addWidget(self.result_list)
        left_frame_layout.addLayout(left_buttons_layout)
        
        left_title = QLabel("TỔNG HỢP")
        left_title.setAlignment(Qt.AlignCenter)
        left_title.setStyleSheet("color: black; font-weight: bold; font-size: 16px; padding: 5px;")

        left_frame = self.createStyledFrame(left_frame_layout)
        
        label_mid_title = QLabel("ẢNH KẾT QUẢ GỬI VỀ:")
        label_mid_title.setAlignment(Qt.AlignCenter)
        label_mid_title.setStyleSheet("color: black; font-weight: bold; font-size: 16px; padding-bottom: 10px;")

        self.status_label = QLabel("...")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setStyleSheet("color: #4CAF50; font-size: 14px; font-weight: bold; margin-bottom: 10px;")

        self.processing_log_label = QLabel("Đang chờ xử lý...")
        self.processing_log_label.setAlignment(Qt.AlignCenter)
        self.processing_log_label.setStyleSheet("color: #333333; font-size: 12px; font-style: italic; margin-bottom: 10px;")

        self.image_info_label = QLabel("Chưa có ảnh nào được nhận.")
        self.image_info_label.setAlignment(Qt.AlignCenter)
        self.image_info_label.setStyleSheet("color: #666666; font-size: 12px; margin-bottom: 10px;")

        self.image_label = QLabel("Đang chờ ảnh từ Raspberry Pi...")
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setStyleSheet("""
            background-color: #dcdcdc;
            border-radius: 12px;
            color: gray;
        """)
        self.image_label.setMinimumSize(800, 600)

        mid_frame_layout = QVBoxLayout()
        mid_frame_layout.addWidget(self.status_label)
        mid_frame_layout.addWidget(self.processing_log_label)
        mid_frame_layout.addWidget(self.image_info_label)
        mid_frame_layout.addStretch()
        mid_frame_layout.addWidget(self.image_label, alignment=Qt.AlignCenter)
        mid_frame_layout.addStretch()

        mid_frame = self.createStyledFrame(mid_frame_layout)

        label_right_title = QLabel("PHÂN TÍCH KẾT QUẢ:")
        label_right_title.setStyleSheet("color: black; font-weight: bold; font-size: 16px; padding-bottom: 10px;")
        label_right_title.setAlignment(Qt.AlignCenter)

        self.result_image_label = QLabel()
        self.result_image_label.setFixedSize(300, 200)
        self.result_image_label.setAlignment(Qt.AlignCenter)
        self.result_image_label.setStyleSheet("""
            background-color: #dcdcdc;
            border-radius: 10px;
        """)
        
        pixmap_placeholder = QPixmap(300, 200)
        pixmap_placeholder.fill(Qt.lightGray)
        self.result_image_label.setPixmap(pixmap_placeholder)

        analysis_layout = QVBoxLayout()
        analysis_layout.setSpacing(15)
        
        def create_analysis_label(text):
            label = QLabel(text)
            label.setStyleSheet("""
                font-size: 14px; padding: 10px 15px; background-color: #f7f7f7;
                border: 1px solid #e0e0e0; border-radius: 5px; color: black;
            """)
            label.setMinimumHeight(40)
            return label

        self.label_time = create_analysis_label("THỜI GIAN BẮN:")
        self.label_target = create_analysis_label("MỤC TIÊU:")
        self.label_score = create_analysis_label("SỐ ĐIỂM:")

        analysis_layout.addWidget(self.label_time)
        analysis_layout.addWidget(self.label_target)
        analysis_layout.addWidget(self.label_score)

        right_frame_layout = QVBoxLayout()
        right_frame_layout.addWidget(self.result_image_label)
        right_frame_layout.addSpacing(10)
        right_frame_layout.addLayout(analysis_layout)
        right_frame_layout.addStretch(1)

        right_frame = self.createStyledFrame(right_frame_layout)

        left_panel = QVBoxLayout()
        left_panel.addWidget(left_title)
        left_panel.addWidget(left_frame)
        
        mid_panel = QVBoxLayout()
        mid_panel.addWidget(label_mid_title)
        mid_panel.addWidget(mid_frame)
        
        right_panel = QVBoxLayout()
        right_panel.addWidget(label_right_title)
        right_panel.addWidget(right_frame)

        content_layout = QHBoxLayout()
        content_layout.setSpacing(20)
        content_layout.addLayout(left_panel, 25)
        content_layout.addLayout(mid_panel, 50)
        content_layout.addLayout(right_panel, 25)

        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.addWidget(main_title)
        main_layout.addSpacing(10)
        main_layout.addLayout(content_layout)

        self.setLayout(main_layout)

    def createStyledFrame(self, inner_layout):
        frame = QFrame()
        frame.setLayout(inner_layout)
        frame.setStyleSheet("""
            QFrame { background-color: white; border-radius: 12px; border: 1px solid #cccccc; }
        """)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(15)
        shadow.setXOffset(0)
        shadow.setYOffset(4)
        shadow.setColor(QColor(0, 0, 0, 50))
        frame.setGraphicsEffect(shadow)
        return frame