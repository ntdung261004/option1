import sys
import time
import logging
import numpy as np
import cv2 
import socket
import threading

from PySide6.QtWidgets import QMainWindow, QMessageBox, QLabel
from PySide6.QtGui import QPixmap, QImage, QIcon
from PySide6.QtCore import Qt, QThread, Signal

# Import các file và module của bạn
from gui.gui import CaptureGUI
from bia_so_4.controller.bia_so_4_controller import BiaSo4Controller
from core.processor import annotate_bia

# Cấu hình logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class ImageReceiverThread(QThread):
    image_received = Signal(QPixmap, int)
    status_updated = Signal(str)
    
    shot_count = 0

    def __init__(self, host, port):
        super().__init__()
        self.host = host
        self.port = port
        self.running = True

    def run(self):
        self.status_updated.emit(f"Đang chờ kết nối trên {self.host}:{self.port}...")
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                s.bind((self.host, self.port))
                s.listen()
                conn, addr = s.accept()
                with conn:
                    self.status_updated.emit(f"Đã kết nối với Raspberry Pi tại {addr}")
                    while self.running:
                        size_data = conn.recv(4)
                        if not size_data:
                            break
                        image_size = int.from_bytes(size_data, 'big')
                        logging.info(f"Kích thước ảnh nhận được: {image_size} bytes")

                        data = b''
                        while len(data) < image_size:
                            packet = conn.recv(image_size - len(data))
                            if not packet:
                                break
                            data += packet
                        
                        if len(data) == image_size:
                            logging.info("Đã nhận đủ dữ liệu ảnh. Đang xử lý...")
                            try:
                                pixmap = QPixmap()
                                if pixmap.loadFromData(data):
                                    self.shot_count += 1
                                    self.image_received.emit(pixmap, self.shot_count)
                                else:
                                    logging.warning("Không thể tạo QPixmap từ dữ liệu nhận được.")
                            except Exception as e:
                                logging.error(f"Lỗi khi xử lý dữ liệu ảnh: {e}")
                        else:
                            logging.warning("Dữ liệu nhận được không đủ kích thước.")
            
            self.status_updated.emit("Kết nối bị đóng.")
        except Exception as e:
            logging.error(f"Lỗi socket không mong đợi: {e}")
            self.status_updated.emit("Lỗi kết nối!")
            self.running = False
    
    def stop(self):
        self.running = False
        try:
            logging.info("Đang dừng luồng nhận ảnh...")
            socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect((self.host, self.port))
        except Exception as e:
            pass

class ImageProcessorThread(QThread):
    results_ready = Signal(QPixmap, str, str, str)
    log_message = Signal(str)

    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.pixmap_to_process = None

    def run(self):
        # Đây là vòng lặp chính của luồng
        while True:
            if self.pixmap_to_process:
                self.log_message.emit("Đang chuyển đổi ảnh...")
                image = self.pixmap_to_process.toImage()
                if image.format() != QImage.Format_RGB32:
                    image = image.convertToFormat(QImage.Format_RGB32)
                s = image.bits().tobytes()
                frame = np.frombuffer(s, np.uint8).reshape((image.height(), image.width(), 4))
                frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
                
                self.log_message.emit("Đang phát hiện mục tiêu...")
                annotated, info = annotate_bia(frame)
                processed_image = annotated
                analysis_time = time.strftime("%H:%M:%S")
                analysis_target = "Không phát hiện"
                analysis_score = "0"

                if info.get("detected") and info.get("center_in_box"):
                    label = info.get("label")
                    box = info.get("box")
                    if label == "bia_so_4":
                        self.log_message.emit(f"Đã phát hiện {label} → Đang xử lý điểm số...")
                        processed_shot_image, score_or_error = self.controller.process_shot_result(frame, box)
                        if processed_shot_image is not None:
                            self.log_message.emit(f"Điểm số {label}: {score_or_error}")
                            processed_image = processed_shot_image
                            analysis_target = f"Bia Số 4"
                            analysis_score = str(score_or_error)
                        else:
                            self.log_message.emit(f"Xử lý {label} thất bại: {score_or_error}")
                            analysis_target = f"Lỗi xử lý Bia Số 4"
                            analysis_score = "Không xác định"
                    else:
                        self.log_message.emit(f"Phát hiện mục tiêu khác ({label}), bỏ qua.")
                else:
                    self.log_message.emit("Không có mục tiêu trong tâm.")
                
                rgb_image = cv2.cvtColor(processed_image, cv2.COLOR_BGR2RGB)
                h, w, ch = rgb_image.shape
                bytes_per_line = ch * w
                q_img = QImage(rgb_image.data, w, h, bytes_per_line, QImage.Format_RGB888)
                processed_pixmap = QPixmap.fromImage(q_img)
                
                self.log_message.emit("Hoàn tất xử lý ảnh!")
                self.results_ready.emit(processed_pixmap, analysis_time, analysis_target, analysis_score)

                # Reset pixmap để luồng chờ ảnh mới
                self.pixmap_to_process = None

            self.msleep(10) # Dừng 10ms để tránh tốn CPU

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Ứng dụng theo dõi mô phỏng")
        self.showMaximized()
        self.gui = CaptureGUI()
        self.setCentralWidget(self.gui)
        
        self.bia_so_4_controller = BiaSo4Controller()
        self.saved_results = []
        
        self.gui.item_clicked.connect(self._show_result_popup)
        
        self.image_receiver_thread = ImageReceiverThread('0.0.0.0', 65432)
        self.image_receiver_thread.image_received.connect(self._handle_new_image)
        self.image_receiver_thread.status_updated.connect(self.gui.status_label.setText)
        self.image_receiver_thread.start()

        self.image_processor_thread = ImageProcessorThread(self.bia_so_4_controller)
        self.image_processor_thread.results_ready.connect(self._update_analysis_results)
        self.image_processor_thread.log_message.connect(self.gui.processing_log_label.setText)
        
        # Tạo ảnh giả 1x1 trong suốt và gán cho luồng xử lý
        empty_pixmap = QPixmap(1, 1)
        empty_pixmap.fill(Qt.transparent)
        self.image_processor_thread.pixmap_to_process = empty_pixmap
        self.image_processor_thread.start()

    def closeEvent(self, event):
        logging.info("Đang đóng ứng dụng, dừng luồng nhận ảnh và xử lý...")
        self.image_receiver_thread.stop()
        self.image_receiver_thread.wait()
        self.image_processor_thread.quit()
        self.image_processor_thread.wait()
        event.accept()

    def _handle_new_image(self, pixmap, shot_count):
        current_datetime = time.strftime("%d-%m-%Y %H:%M:%S")
        self.gui.image_info_label.setText(f"Ảnh nhận được lúc: {current_datetime} | Phát bắn thứ: {shot_count}")

        label_size = self.gui.image_label.size()
        scaled_pixmap = pixmap.scaled(label_size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.gui.image_label.setPixmap(scaled_pixmap)
        self.gui.image_label.setText("")

        self.image_processor_thread.pixmap_to_process = pixmap
        self.gui.processing_log_label.setText("Đang xử lý...")

    def _update_analysis_results(self, processed_pixmap, analysis_time, analysis_target, analysis_score):
        # Kiểm tra kích thước của ảnh. Nếu là ảnh 1x1, tức là ảnh giả, thì bỏ qua.
        if processed_pixmap.width() == 1 and processed_pixmap.height() == 1:
            return

        result_data = {
            "time": analysis_time,
            "target": analysis_target,
            "score": analysis_score,
            "processed_image": processed_pixmap
        }
        
        self.saved_results.append(result_data)
        item_text = f"Kết quả {len(self.saved_results)}: {analysis_score} điểm"
        self.gui.result_list.addItem(item_text)

        scaled_processed_pixmap = processed_pixmap.scaled(
            self.gui.result_image_label.size(),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation
        )
        self.gui.result_image_label.setPixmap(scaled_processed_pixmap)
        self.gui.label_time.setText(f"THỜI GIAN BẮN: {analysis_time}")
        self.gui.label_target.setText(f"MỤC TIÊU: {analysis_target}")
        self.gui.label_score.setText(f"SỐ ĐIỂM: {analysis_score}")
        
    def _show_result_popup(self, item_index):
        if item_index < len(self.saved_results):
            result = self.saved_results[item_index]
            
            msg = QMessageBox()
            msg.setWindowTitle(f"Chi tiết Kết quả {item_index + 1}")
            msg.setIcon(QMessageBox.NoIcon)
            msg.setStyleSheet("""
                QMessageBox { background-color: #f0f0f0; border-radius: 10px; }
                QMessageBox QLabel { color: #333333; font-size: 14px; }
                QMessageBox QPushButton {
                    background-color: #4CAF50; color: white; padding: 10px 20px;
                    border: none; border-radius: 10px; font-weight: bold; font-size: 14px;
                }
                QMessageBox QPushButton:hover { background-color: #45a049; }
            """)

            html_content = f"""
            <html>
            <head>
                <style>
                    body {{ font-family: Arial, sans-serif; }}
                    h3 {{ color: #4CAF50; }}
                    p {{ margin: 5px 0; }}
                    strong {{ color: #555555; }}
                </style>
            </head>
            <body>
                <h3>Phân Tích Kết Quả</h3>
                <p><strong>Thời gian bắn:</strong> {result['time']}</p>
                <p><strong>Mục tiêu:</strong> {result['target']}</p>
                <p><strong>Số điểm:</strong> {result['score']}</p>
            </body>
            </html>
            """
            msg.setText(html_content)

            label = QLabel()
            label.setPixmap(result['processed_image'].scaled(
                500, 400, Qt.KeepAspectRatio, Qt.SmoothTransformation
            ))
            msg.layout().addWidget(label)
            
            msg.exec()