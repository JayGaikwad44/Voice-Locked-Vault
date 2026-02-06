"""
Voice-Locked Vault - Enhanced with File Move/Restore System
Features: Auto-move files to vault, restore to original location, secure deletion
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import sqlite3
import bcrypt
import smtplib
import random
import os
import sys
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from cryptography.fernet import Fernet
import numpy as np
from pathlib import Path
import shutil
import json
from datetime import datetime
import traceback
import threading
import time
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('vault_operations.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Audio libraries
try:
    import pygame
    PYGAME_AVAILABLE = True
except ImportError:
    PYGAME_AVAILABLE = False
    logger.warning("pygame not available. Background music disabled.")

try:
    import pyttsx3
    PYTTSX3_AVAILABLE = True
except ImportError:
    PYTTSX3_AVAILABLE = False
    logger.warning("pyttsx3 not available. Welcome message disabled.")

try:
    import speech_recognition as sr
    SPEECH_REC_AVAILABLE = True
except ImportError:
    SPEECH_REC_AVAILABLE = False
    logger.warning("speech_recognition not available. Voice features disabled.")

# ==================== CONFIGURATION ====================
class Config:
    DB_PATH = "vault_system.db"
    VAULT_FOLDER = "secure_vault"
    VOICE_FOLDER = "voice_data"
    CONFIG_FILE = "vault_config.json"
    BACKGROUND_MUSIC = "background.mp3"
    FILE_METADATA = "file_metadata.json"
    
    # Email Configuration
    SMTP_SERVER = "smtp.gmail.com"
    SMTP_PORT = 587
    SENDER_EMAIL = "gjay81409@gmail.com"
    SENDER_PASSWORD = "kyzt frea yktb xrjw"
    
    # UI Colors - Modern Dark Theme
    MAIN_BG = "#151925"
    PRIMARY_BLUE = "#4A90E2"
    DARK_BLUE = "#2E5C8A"
    LIGHT_BLUE = "#E8F4FF"
    ACCENT_CYAN = "#8FE8F3"
    WHITE = "#FFFFFF"
    LIGHT_GRAY = "#2A2E3F"
    MEDIUM_GRAY = "#3A3E4F"
    DARK_GRAY = "#666666"
    TEXT_DARK = "#E0E0E0"
    TEXT_LIGHT = "#B0B0B0"
    SUCCESS_GREEN = "#4CAF50"
    ERROR_RED = "#FF5050"
    WARNING_ORANGE = "#FF9800"
    CARD_BG = "#1E2230"

# ==================== FILE METADATA MANAGER ====================
class FileMetadataManager:
    """Manages original file path metadata for restoration"""
    
    def __init__(self, metadata_file=Config.FILE_METADATA):
        self.metadata_file = metadata_file
        self.metadata = self._load_metadata()
    
    def _load_metadata(self):
        """Load metadata from JSON file"""
        try:
            if os.path.exists(self.metadata_file):
                with open(self.metadata_file, 'r') as f:
                    return json.load(f)
            return {}
        except Exception as e:
            logger.error(f"Failed to load metadata: {e}")
            return {}
    
    def _save_metadata(self):
        """Save metadata to JSON file"""
        try:
            with open(self.metadata_file, 'w') as f:
                json.dump(self.metadata, f, indent=4)
            logger.info("Metadata saved successfully")
        except Exception as e:
            logger.error(f"Failed to save metadata: {e}")
    
    def store_original_path(self, encrypted_filename, original_path):
        """Store original file path for later restoration"""
        try:
            self.metadata[encrypted_filename] = {
                'original_path': original_path,
                'original_dir': os.path.dirname(original_path),
                'original_name': os.path.basename(original_path),
                'locked_at': datetime.now().isoformat()
            }
            self._save_metadata()
            logger.info(f"Stored metadata for {encrypted_filename}")
            return True
        except Exception as e:
            logger.error(f"Failed to store metadata: {e}")
            return False
    
    def get_original_path(self, encrypted_filename):
        """Retrieve original file path"""
        return self.metadata.get(encrypted_filename, {}).get('original_path')
    
    def get_original_dir(self, encrypted_filename):
        """Retrieve original directory"""
        return self.metadata.get(encrypted_filename, {}).get('original_dir')
    
    def remove_metadata(self, encrypted_filename):
        """Remove metadata entry"""
        try:
            if encrypted_filename in self.metadata:
                del self.metadata[encrypted_filename]
                self._save_metadata()
                logger.info(f"Removed metadata for {encrypted_filename}")
            return True
        except Exception as e:
            logger.error(f"Failed to remove metadata: {e}")
            return False
    
    def get_all_metadata(self):
        """Get all metadata entries"""
        return self.metadata

# ==================== SECURE FILE MANAGER ====================
class SecureFileManager:
    """Handles secure file operations: move, restore, delete"""
    
    def __init__(self, vault_folder=Config.VAULT_FOLDER):
        self.vault_folder = vault_folder
        self.metadata_manager = FileMetadataManager()
        self._ensure_vault_exists()
    
    def _ensure_vault_exists(self):
        """Create vault folder if it doesn't exist"""
        try:
            os.makedirs(self.vault_folder, exist_ok=True)
            logger.info(f"Vault folder ready: {self.vault_folder}")
        except Exception as e:
            logger.error(f"Failed to create vault folder: {e}")
            raise
    
    def move_file_to_vault(self, file_path, encrypted_filename):
        """Move file from original location to vault and delete original"""
        try:
            if not os.path.exists(file_path):
                error_msg = f"Source file not found: {file_path}"
                logger.error(error_msg)
                return False, None, error_msg
            
            if not os.path.isfile(file_path):
                error_msg = f"Path is not a file: {file_path}"
                logger.error(error_msg)
                return False, None, error_msg
            
            original_path = os.path.abspath(file_path)
            vault_path = os.path.join(self.vault_folder, encrypted_filename)
            
            logger.info(f"Moving file to vault:")
            logger.info(f"  Source: {original_path}")
            logger.info(f"  Destination: {vault_path}")
            
            if not self.metadata_manager.store_original_path(encrypted_filename, original_path):
                error_msg = "Failed to store file metadata"
                logger.error(error_msg)
                return False, None, error_msg
            
            shutil.copy2(file_path, vault_path)
            logger.info(f"✓ File copied to vault: {vault_path}")
            
            if not os.path.exists(vault_path):
                error_msg = "Vault copy verification failed"
                logger.error(error_msg)
                self.metadata_manager.remove_metadata(encrypted_filename)
                return False, None, error_msg
            
            try:
                os.remove(file_path)
                logger.info(f"✓ Original file deleted: {original_path}")
            except Exception as e:
                logger.warning(f"Failed to delete original file: {e}")
                logger.info("File is in vault but original still exists")
            
            logger.info(f"✓✓ File successfully moved to vault: {encrypted_filename}")
            return True, vault_path, None
            
        except PermissionError as e:
            error_msg = f"Permission denied: {str(e)}"
            logger.error(error_msg)
            self.metadata_manager.remove_metadata(encrypted_filename)
            return False, None, error_msg
        
        except Exception as e:
            error_msg = f"Failed to move file to vault: {str(e)}"
            logger.error(error_msg)
            logger.error(traceback.format_exc())
            self.metadata_manager.remove_metadata(encrypted_filename)
            return False, None, error_msg
    
    def restore_file_from_vault(self, encrypted_filename, custom_restore_path=None):
        """Restore file from vault to original location and delete vault copy"""
        try:
            vault_path = os.path.join(self.vault_folder, encrypted_filename)
            
            if not os.path.exists(vault_path):
                error_msg = f"File not found in vault: {encrypted_filename}"
                logger.error(error_msg)
                return False, None, error_msg
            
            if custom_restore_path:
                restore_path = custom_restore_path
                logger.info(f"Using custom restore path: {restore_path}")
            else:
                original_path = self.metadata_manager.get_original_path(encrypted_filename)
                if not original_path:
                    error_msg = "Original path not found in metadata"
                    logger.error(error_msg)
                    return False, None, error_msg
                restore_path = original_path
            
            restore_dir = os.path.dirname(restore_path)
            if restore_dir and not os.path.exists(restore_dir):
                try:
                    os.makedirs(restore_dir, exist_ok=True)
                    logger.info(f"Created restore directory: {restore_dir}")
                except Exception as e:
                    error_msg = f"Failed to create restore directory: {e}"
                    logger.error(error_msg)
                    return False, None, error_msg
            
            logger.info(f"Restoring file from vault:")
            logger.info(f"  Source: {vault_path}")
            logger.info(f"  Destination: {restore_path}")
            
            if os.path.exists(restore_path):
                base, ext = os.path.splitext(restore_path)
                counter = 1
                while os.path.exists(f"{base}_restored_{counter}{ext}"):
                    counter += 1
                restore_path = f"{base}_restored_{counter}{ext}"
                logger.info(f"File exists, using new name: {restore_path}")
            
            shutil.copy2(vault_path, restore_path)
            logger.info(f"✓ File copied to restore location: {restore_path}")
            
            if not os.path.exists(restore_path):
                error_msg = "Restore verification failed"
                logger.error(error_msg)
                return False, None, error_msg
            
            try:
                os.remove(vault_path)
                logger.info(f"✓ Vault copy deleted: {vault_path}")
            except Exception as e:
                logger.warning(f"Failed to delete vault copy: {e}")
                logger.info("File restored but vault copy still exists")
            
            self.metadata_manager.remove_metadata(encrypted_filename)
            
            logger.info(f"✓✓ File successfully restored: {restore_path}")
            return True, restore_path, None
            
        except PermissionError as e:
            error_msg = f"Permission denied: {str(e)}"
            logger.error(error_msg)
            return False, None, error_msg
        
        except Exception as e:
            error_msg = f"Failed to restore file from vault: {str(e)}"
            logger.error(error_msg)
            logger.error(traceback.format_exc())
            return False, None, error_msg
    
    def secure_delete_from_vault(self, encrypted_filename):
        """Securely delete file from vault (without restoration)"""
        try:
            vault_path = os.path.join(self.vault_folder, encrypted_filename)
            
            if not os.path.exists(vault_path):
                error_msg = f"File not found in vault: {encrypted_filename}"
                logger.warning(error_msg)
                return False, error_msg
            
            logger.info(f"Securely deleting from vault: {vault_path}")
            
            os.remove(vault_path)
            logger.info(f"✓ File deleted from vault: {encrypted_filename}")
            
            self.metadata_manager.remove_metadata(encrypted_filename)
            
            logger.info(f"✓✓ File securely deleted: {encrypted_filename}")
            return True, None
            
        except Exception as e:
            error_msg = f"Failed to delete file from vault: {str(e)}"
            logger.error(error_msg)
            return False, error_msg
    
    def get_vault_file_path(self, encrypted_filename):
        """Get full path of file in vault"""
        return os.path.join(self.vault_folder, encrypted_filename)
    
    def list_vault_files(self):
        """List all files in vault"""
        try:
            if not os.path.exists(self.vault_folder):
                return []
            return [f for f in os.listdir(self.vault_folder) if os.path.isfile(os.path.join(self.vault_folder, f))]
        except Exception as e:
            logger.error(f"Failed to list vault files: {e}")
            return []

# ==================== AUDIO MANAGER ====================
class AudioManager:
    def __init__(self):
        self.music_enabled = True
        self.music_initialized = False
        self.tts_engine = None
        
        if PYGAME_AVAILABLE:
            try:
                pygame.mixer.init()
                self.music_initialized = True
            except Exception as e:
                logger.error(f"Pygame mixer initialization failed: {e}")
        
        if PYTTSX3_AVAILABLE:
            try:
                self.tts_engine = pyttsx3.init()
                self.tts_engine.setProperty('rate', 150)
                self.tts_engine.setProperty('volume', 0.1)
            except Exception as e:
                logger.error(f"TTS engine initialization failed: {e}")
    
    def play_background_music(self):
        """Play background music in loop with lower volume"""
        if not self.music_initialized:
            return
        
        def play():
            try:
                if os.path.exists(Config.BACKGROUND_MUSIC):
                    pygame.mixer.music.load(Config.BACKGROUND_MUSIC)
                    pygame.mixer.music.set_volume(0.15)
                    pygame.mixer.music.play(-1)
                else:
                    logger.warning(f"Background music file not found: {Config.BACKGROUND_MUSIC}")
            except Exception as e:
                logger.error(f"Failed to play background music: {e}")
        
        thread = threading.Thread(target=play, daemon=True)
        thread.start()
    
    def toggle_music(self):
        if not self.music_initialized:
            return False
        
        try:
            if self.music_enabled:
                pygame.mixer.music.pause()
                self.music_enabled = False
            else:
                pygame.mixer.music.unpause()
                self.music_enabled = True
            return self.music_enabled
        except Exception as e:
            logger.error(f"Failed to toggle music: {e}")
            return self.music_enabled
    
    def speak_welcome(self, username):
        if not self.tts_engine:
            return
        
        def speak():
            try:
                message = f"Welcome {username}"
                self.tts_engine.say(message)
                self.tts_engine.runAndWait()
            except Exception as e:
                logger.error(f"TTS error: {e}")
        
        thread = threading.Thread(target=speak, daemon=True)
        thread.start()

# ==================== VOICE RECOGNIZER ====================
class VoiceRecognizer:
    def __init__(self):
        self.recognizer = sr.Recognizer() if SPEECH_REC_AVAILABLE else None
        self.last_recognized_text = ""
    
    def record_and_recognize(self, callback):
        if not self.recognizer:
            callback(False, "Speech recognition not available")
            return
        
        def record():
            try:
                with sr.Microphone() as source:
                    callback(True, "🎙️ Listening... Speak now!")
                    self.recognizer.adjust_for_ambient_noise(source, duration=0.5)
                    audio = self.recognizer.listen(source, timeout=5, phrase_time_limit=5)
                    
                    callback(True, "🔍 Recognizing...")
                    text = self.recognizer.recognize_google(audio)
                    self.last_recognized_text = text
                    callback(True, f"✅ Captured: '{text}'", text)
            except sr.WaitTimeoutError:
                callback(False, "❌ No speech detected. Please try again.")
            except sr.UnknownValueError:
                callback(False, "❌ Could not understand. Please speak clearly.")
            except sr.RequestError as e:
                callback(False, f"❌ Recognition service error: {e}")
            except Exception as e:
                callback(False, f"❌ Error: {str(e)}")
        
        thread = threading.Thread(target=record, daemon=True)
        thread.start()

# ==================== DATABASE MANAGER ====================
class DatabaseManager:
    def __init__(self):
        self.conn = sqlite3.connect(Config.DB_PATH, check_same_thread=False)
        self.cursor = self.conn.cursor()
        self.create_tables()
    
    def create_tables(self):
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                voice_phrase TEXT,
                voice_setup_complete INTEGER DEFAULT 0,
                encryption_key TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS vault_files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                original_filename TEXT NOT NULL,
                encrypted_filename TEXT NOT NULL,
                file_size INTEGER,
                added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        ''')
        
        self.conn.commit()
    
    def create_user(self, username, email, password):
        password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt())
        encryption_key = Fernet.generate_key().decode()
        
        try:
            self.cursor.execute('''
                INSERT INTO users (username, email, password_hash, encryption_key)
                VALUES (?, ?, ?, ?)
            ''', (username, email, password_hash, encryption_key))
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False
    
    def verify_user(self, username, password):
        self.cursor.execute('SELECT id, password_hash FROM users WHERE username = ?', (username,))
        result = self.cursor.fetchone()
        
        if result and bcrypt.checkpw(password.encode(), result[1]):
            return result[0]
        return None
    
    def get_user_info(self, user_id):
        self.cursor.execute('SELECT * FROM users WHERE id = ?', (user_id,))
        return self.cursor.fetchone()
    
    def update_voice_phrase(self, user_id, voice_phrase):
        self.cursor.execute('''
            UPDATE users SET voice_phrase = ?, voice_setup_complete = 1
            WHERE id = ?
        ''', (voice_phrase, user_id))
        self.conn.commit()
    
    def get_user_by_email(self, email):
        self.cursor.execute('SELECT * FROM users WHERE email = ?', (email,))
        return self.cursor.fetchone()
    
    def update_password(self, user_id, new_password):
        password_hash = bcrypt.hashpw(new_password.encode(), bcrypt.gensalt())
        self.cursor.execute('UPDATE users SET password_hash = ? WHERE id = ?', 
                          (password_hash, user_id))
        self.conn.commit()
    
    def add_vault_file(self, user_id, original_filename, encrypted_filename, file_size):
        self.cursor.execute('''
            INSERT INTO vault_files (user_id, original_filename, encrypted_filename, file_size)
            VALUES (?, ?, ?, ?)
        ''', (user_id, original_filename, encrypted_filename, file_size))
        self.conn.commit()
    
    def get_user_files(self, user_id):
        self.cursor.execute('''
            SELECT id, original_filename, file_size, added_at 
            FROM vault_files WHERE user_id = ?
        ''', (user_id,))
        return self.cursor.fetchall()
    
    def get_file_info(self, file_id):
        self.cursor.execute('SELECT * FROM vault_files WHERE id = ?', (file_id,))
        return self.cursor.fetchone()
    
    def delete_vault_file(self, file_id):
        self.cursor.execute('DELETE FROM vault_files WHERE id = ?', (file_id,))
        self.conn.commit()
    
    def close(self):
        self.conn.close()

# ==================== EMAIL SERVICE ====================
class EmailService:
    @staticmethod
    def send_otp(to_email, otp, purpose="verification"):
        try:
            msg = MIMEMultipart()
            msg['From'] = Config.SENDER_EMAIL
            msg['To'] = to_email
            msg['Subject'] = f"Voice-Locked Vault - {'Password Reset' if purpose == 'reset' else 'Registration'} OTP"
            
            body = f"""
            <html>
                <body style="font-family: Arial, sans-serif; padding: 20px;">
                    <div style="background: linear-gradient(135deg, #4A90E2 0%, #2E5C8A 100%); padding: 20px; border-radius: 10px;">
                        <h2 style="color: white;">🔐 Voice-Locked Vault</h2>
                    </div>
                    <div style="padding: 20px; background: #f5f5f5; margin-top: 20px; border-radius: 10px;">
                        <p style="font-size: 16px;">Your OTP is:</p>
                        <h1 style="color: #4A90E2; font-size: 32px; letter-spacing: 5px;">{otp}</h1>
                        <p style="color: #666;">This OTP will expire in 10 minutes.</p>
                    </div>
                </body>
            </html>
            """
            
            msg.attach(MIMEText(body, 'html'))
            
            server = smtplib.SMTP(Config.SMTP_SERVER, Config.SMTP_PORT)
            server.starttls()
            server.login(Config.SENDER_EMAIL, Config.SENDER_PASSWORD)
            server.send_message(msg)
            server.quit()
            return True
        except Exception as e:
            logger.error(f"Email error: {e}")
            return False

# ==================== FILE ENCRYPTION ====================
class FileEncryption:
    @staticmethod
    def encrypt_file(filepath, user_encryption_key):
        try:
            fernet = Fernet(user_encryption_key.encode())
            with open(filepath, 'rb') as f:
                file_data = f.read()
            return fernet.encrypt(file_data)
        except Exception as e:
            raise Exception(f"Encryption failed: {str(e)}")
    
    @staticmethod
    def decrypt_file(encrypted_data, user_encryption_key):
        try:
            fernet = Fernet(user_encryption_key.encode())
            return fernet.decrypt(encrypted_data)
        except Exception as e:
            raise Exception(f"Decryption failed: {str(e)}")

# ==================== MODERN UI COMPONENTS ====================
class ModernButton(tk.Canvas):
    def __init__(self, parent, text, command, icon="", **kwargs):
        width = kwargs.get('width', 200)
        height = kwargs.get('height', 45)
        bg_color = kwargs.get('bg', Config.MAIN_BG)
        super().__init__(parent, width=width, height=height, 
                        bg=bg_color, highlightthickness=0)
        
        self.command = command
        self.default_color = kwargs.get('button_color', Config.PRIMARY_BLUE)
        self.hover_color = kwargs.get('hover_color', Config.ACCENT_CYAN)
        self.text_color = kwargs.get('text_color', Config.WHITE)
        
        self.rect = self.create_rectangle(2, 2, width-2, height-2, 
                                         fill=self.default_color, 
                                         outline='', tags='button')
        
        display_text = f"{icon}  {text}" if icon else text
        self.text = self.create_text(width//2, height//2, 
                                     text=display_text, 
                                     fill=self.text_color, 
                                     font=('Segoe UI', 11, 'bold'))
        
        self.bind('<Enter>', self.on_enter)
        self.bind('<Leave>', self.on_leave)
        self.bind('<Button-1>', self.on_click)
    
    def on_enter(self, e):
        self.itemconfig(self.rect, fill=self.hover_color)
        self.config(cursor='hand2')
    
    def on_leave(self, e):
        self.itemconfig(self.rect, fill=self.default_color)
        self.config(cursor='')
    
    def on_click(self, e):
        if self.command:
            self.command()

# ==================== MAIN APPLICATION ====================
class VoiceLockedVault:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("🔐 Voice-Locked Vault")
        
        window_width = 1000
        window_height = 700
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = (screen_width - window_width) // 2
        y = (screen_height - window_height) // 2
        self.root.geometry(f"{window_width}x{window_height}+{x}+{y}")
        self.root.minsize(900, 650)
        self.root.configure(bg=Config.MAIN_BG)
        
        self.db = DatabaseManager()
        self.audio_manager = AudioManager()
        self.voice_recognizer = VoiceRecognizer()
        self.file_manager = SecureFileManager()
        self.current_user_id = None
        self.otp_cache = {}
        
        os.makedirs(Config.VAULT_FOLDER, exist_ok=True)
        os.makedirs(Config.VOICE_FOLDER, exist_ok=True)
        
        self.music_btn = None
        self.create_music_control()
        
        self.vault_music_btn = None
        
        self.audio_manager.play_background_music()
        
        self.show_login_page()
        
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
    
    def create_music_control(self):
        self.music_btn = tk.Label(self.root, text="🔊", 
                                 font=('Arial', 20), 
                                 fg=Config.ACCENT_CYAN, 
                                 bg=Config.MAIN_BG, 
                                 cursor='hand2',
                                 padx=10, pady=5)
        self.music_btn.place(relx=0.97, rely=0.02, anchor='ne')
        self.music_btn.bind('<Button-1>', self.toggle_music)
        self.music_btn.bind('<Enter>', lambda e: self.music_btn.config(fg=Config.WHITE))
        self.music_btn.bind('<Leave>', lambda e: self.music_btn.config(fg=Config.ACCENT_CYAN))
    
    def toggle_music(self, event=None):
        is_enabled = self.audio_manager.toggle_music()
        self.music_btn.config(text="🔊" if is_enabled else "🔇")
    
    def clear_window(self):
        for widget in self.root.winfo_children():
            if widget != self.music_btn:
                widget.destroy()
        self.vault_music_btn = None
    
    def create_centered_container(self, width=500):
        container = tk.Frame(self.root, bg=Config.MAIN_BG, width=width)
        container.place(relx=0.5, rely=0.5, anchor='center')
        return container
    
    def create_entry_field(self, parent, label_text, show=None):
        container = tk.Frame(parent, bg=Config.MAIN_BG)
        container.pack(pady=8, fill='x', padx=40)
        
        tk.Label(container, text=label_text, 
                font=('Segoe UI', 10, 'bold'), 
                fg=Config.TEXT_DARK, bg=Config.MAIN_BG,
                anchor='w').pack(fill='x', pady=(0, 5))
        
        entry = tk.Entry(container, font=('Segoe UI', 11), 
                        bg=Config.LIGHT_GRAY, fg=Config.WHITE,
                        relief='flat', bd=0, show=show,
                        insertbackground=Config.WHITE)
        entry.pack(fill='x', ipady=10, ipadx=10)
        
        entry.bind('<FocusIn>', lambda e: entry.config(bg=Config.MEDIUM_GRAY))
        entry.bind('<FocusOut>', lambda e: entry.config(bg=Config.LIGHT_GRAY))
        
        return entry
    
    # ==================== LOGIN PAGE ====================
    def show_login_page(self):
        self.clear_window()
        
        container = self.create_centered_container(450)
        
        tk.Label(container, text="🔐 Voice-Locked Vault", 
                font=('Segoe UI', 28, 'bold'), 
                fg=Config.WHITE, bg=Config.MAIN_BG).pack(pady=(0, 5))
        
        tk.Label(container, text="Secure Your Files with Your Voice", 
                font=('Segoe UI', 11), 
                fg=Config.ACCENT_CYAN, bg=Config.MAIN_BG).pack(pady=(0, 40))
        
        username_entry = self.create_entry_field(container, "👤 Username")
        password_entry = self.create_entry_field(container, "🔒 Password", show='•')
        
        forgot_frame = tk.Frame(container, bg=Config.MAIN_BG)
        forgot_frame.pack(pady=10, fill='x', padx=40)
        
        forgot_link = tk.Label(forgot_frame, text="Forgot Password?", 
                              font=('Segoe UI', 9, 'bold', 'underline'), 
                              fg=Config.ERROR_RED, bg=Config.MAIN_BG, 
                              cursor='hand2')
        forgot_link.pack(anchor='e')
        forgot_link.bind('<Button-1>', lambda e: self.show_forgot_password_page())
        
        def login_action():
            username = username_entry.get().strip()
            password = password_entry.get().strip()
            
            if not username or not password:
                messagebox.showerror("Error", "Please fill all fields")
                return
            
            user_id = self.db.verify_user(username, password)
            if user_id:
                self.current_user_id = user_id
                user_info = self.db.get_user_info(user_id)
                
                self.audio_manager.speak_welcome(username)
                
                if user_info[5]:
                    self.show_dashboard()
                else:
                    self.show_voice_setup()
            else:
                messagebox.showerror("Error", "Invalid credentials")
        
        btn_frame = tk.Frame(container, bg=Config.MAIN_BG)
        btn_frame.pack(pady=25)
        
        login_btn = ModernButton(btn_frame, "Sign In", login_action, 
                                icon="→", width=280, height=48)
        login_btn.pack()
        
        signup_frame = tk.Frame(container, bg=Config.MAIN_BG)
        signup_frame.pack(pady=15)
        
        tk.Label(signup_frame, text="Don't have an account?", 
                font=('Segoe UI', 9), fg=Config.TEXT_LIGHT, 
                bg=Config.MAIN_BG).pack(side='left', padx=5)
        
        signup_link = tk.Label(signup_frame, text="Sign Up", 
                              font=('Segoe UI', 9, 'bold', 'underline'), 
                              fg=Config.ACCENT_CYAN, bg=Config.MAIN_BG, 
                              cursor='hand2')
        signup_link.pack(side='left')
        signup_link.bind('<Button-1>', lambda e: self.show_signup_page())
    
    # ==================== SIGNUP PAGE ====================
    def show_signup_page(self):
        self.clear_window()
        
        container = self.create_centered_container(450)
        
        tk.Label(container, text="📝 Create Account", 
                font=('Segoe UI', 28, 'bold'), 
                fg=Config.WHITE, bg=Config.MAIN_BG).pack(pady=(0, 5))
        
        tk.Label(container, text="Join Voice-Locked Vault", 
                font=('Segoe UI', 11), 
                fg=Config.ACCENT_CYAN, bg=Config.MAIN_BG).pack(pady=(0, 30))
        
        username_entry = self.create_entry_field(container, "👤 Username")
        email_entry = self.create_entry_field(container, "📧 Email")
        password_entry = self.create_entry_field(container, "🔒 Password", show='•')
        confirm_entry = self.create_entry_field(container, "🔒 Confirm Password", show='•')
        
        otp_frame = tk.Frame(container, bg=Config.MAIN_BG)
        otp_frame.pack(pady=15, fill='x', padx=40)
        
        tk.Label(otp_frame, text="🔑 OTP (Check Email)", 
                font=('Segoe UI', 10, 'bold'), 
                fg=Config.TEXT_DARK, bg=Config.MAIN_BG,
                anchor='w').pack(fill='x', pady=(0, 5))
        
        otp_entry = tk.Entry(otp_frame, font=('Segoe UI', 11), 
                            bg=Config.LIGHT_GRAY, fg=Config.WHITE,
                            relief='flat', bd=0,
                            insertbackground=Config.WHITE)
        otp_entry.pack(fill='x', ipady=10, ipadx=10)
        otp_entry.bind('<FocusIn>', lambda e: otp_entry.config(bg=Config.MEDIUM_GRAY))
        otp_entry.bind('<FocusOut>', lambda e: otp_entry.config(bg=Config.LIGHT_GRAY))
        
        self.otp_sent = False
        
        def send_otp():
            email = email_entry.get().strip()
            if not email:
                messagebox.showerror("Error", "Please enter email first")
                return
            
            otp = str(random.randint(100000, 999999))
            if EmailService.send_otp(email, otp):
                self.otp_cache[email] = otp
                self.otp_sent = True
                messagebox.showinfo("Success", "OTP sent to your email!")
            else:
                messagebox.showerror("Error", "Failed to send OTP")
        
        send_otp_btn = ModernButton(otp_frame, "Send OTP", send_otp,
                                    icon="📨", width=200, height=40,
                                    bg=Config.MAIN_BG)
        send_otp_btn.pack(pady=10)
        
        def signup_action():
            username = username_entry.get().strip()
            email = email_entry.get().strip()
            password = password_entry.get().strip()
            confirm = confirm_entry.get().strip()
            otp = otp_entry.get().strip()
            
            if not all([username, email, password, confirm, otp]):
                messagebox.showerror("Error", "Please fill all fields")
                return
            
            if password != confirm:
                messagebox.showerror("Error", "Passwords don't match")
                return
            
            if len(password) < 6:
                messagebox.showerror("Error", "Password must be at least 6 characters")
                return
            
            if email not in self.otp_cache or self.otp_cache[email] != otp:
                messagebox.showerror("Error", "Invalid OTP")
                return
            
            if self.db.create_user(username, email, password):
                messagebox.showinfo("Success", "Account created! Please login.")
                del self.otp_cache[email]
                self.show_login_page()
            else:
                messagebox.showerror("Error", "Username or email already exists")
        
        btn_frame = tk.Frame(container, bg=Config.MAIN_BG)
        btn_frame.pack(pady=25)
        
        signup_btn = ModernButton(btn_frame, "Create Account", signup_action,
                                 icon="✓", width=280, height=48)
        signup_btn.pack()
        
        back_frame = tk.Frame(container, bg=Config.MAIN_BG)
        back_frame.pack(pady=15)
        
        tk.Label(back_frame, text="Already have an account?", 
                font=('Segoe UI', 9), fg=Config.TEXT_LIGHT, 
                bg=Config.MAIN_BG).pack(side='left', padx=5)
        
        back_link = tk.Label(back_frame, text="Sign In", 
                            font=('Segoe UI', 9, 'bold', 'underline'), 
                            fg=Config.ACCENT_CYAN, bg=Config.MAIN_BG, 
                            cursor='hand2')
        back_link.pack(side='left')
        back_link.bind('<Button-1>', lambda e: self.show_login_page())
    
    # ==================== FORGOT PASSWORD PAGE ====================
    def show_forgot_password_page(self):
        self.clear_window()
        
        container = self.create_centered_container(450)
        
        tk.Label(container, text="🔓 Reset Password", 
                font=('Segoe UI', 28, 'bold'), 
                fg=Config.WHITE, bg=Config.MAIN_BG).pack(pady=(0, 5))
        
        tk.Label(container, text="Recover Your Account", 
                font=('Segoe UI', 11), 
                fg=Config.ACCENT_CYAN, bg=Config.MAIN_BG).pack(pady=(0, 30))
        
        email_entry = self.create_entry_field(container, "📧 Email")
        
        otp_frame = tk.Frame(container, bg=Config.MAIN_BG)
        otp_frame.pack(pady=15, fill='x', padx=40)
        
        tk.Label(otp_frame, text="🔑 OTP", 
                font=('Segoe UI', 10, 'bold'), 
                fg=Config.TEXT_DARK, bg=Config.MAIN_BG,
                anchor='w').pack(fill='x', pady=(0, 5))
        
        otp_entry = tk.Entry(otp_frame, font=('Segoe UI', 11), 
                            bg=Config.LIGHT_GRAY, fg=Config.WHITE,
                            relief='flat', bd=0,
                            insertbackground=Config.WHITE)
        otp_entry.pack(fill='x', ipady=10, ipadx=10)
        otp_entry.bind('<FocusIn>', lambda e: otp_entry.config(bg=Config.MEDIUM_GRAY))
        otp_entry.bind('<FocusOut>', lambda e: otp_entry.config(bg=Config.LIGHT_GRAY))
        
        def send_reset_otp():
            email = email_entry.get().strip()
            if not email:
                messagebox.showerror("Error", "Please enter email")
                return
            
            user = self.db.get_user_by_email(email)
            if not user:
                messagebox.showerror("Error", "Email not found")
                return
            
            otp = str(random.randint(100000, 999999))
            if EmailService.send_otp(email, otp, "reset"):
                self.otp_cache[email] = otp
                messagebox.showinfo("Success", "OTP sent to your email!")
            else:
                messagebox.showerror("Error", "Failed to send OTP")
        
        send_otp_btn = ModernButton(otp_frame, "Send OTP", send_reset_otp,
                                    icon="📨", width=200, height=40,
                                    bg=Config.MAIN_BG)
        send_otp_btn.pack(pady=10)
        
        new_password_entry = self.create_entry_field(container, "🔒 New Password", show='•')
        confirm_password_entry = self.create_entry_field(container, "🔒 Confirm Password", show='•')
        
        def reset_password():
            email = email_entry.get().strip()
            otp = otp_entry.get().strip()
            new_password = new_password_entry.get().strip()
            confirm = confirm_password_entry.get().strip()
            
            if not all([email, otp, new_password, confirm]):
                messagebox.showerror("Error", "Please fill all fields")
                return
            
            if new_password != confirm:
                messagebox.showerror("Error", "Passwords don't match")
                return
            
            if len(new_password) < 6:
                messagebox.showerror("Error", "Password must be at least 6 characters")
                return
            
            if email not in self.otp_cache or self.otp_cache[email] != otp:
                messagebox.showerror("Error", "Invalid OTP")
                return
            
            user = self.db.get_user_by_email(email)
            if user:
                self.db.update_password(user[0], new_password)
                del self.otp_cache[email]
                messagebox.showinfo("Success", "Password reset successful!")
                self.show_login_page()
            else:
                messagebox.showerror("Error", "User not found")
        
        btn_frame = tk.Frame(container, bg=Config.MAIN_BG)
        btn_frame.pack(pady=25)
        
        reset_btn = ModernButton(btn_frame, "Reset Password", reset_password,
                                icon="✓", width=280, height=48)
        reset_btn.pack()
        
        back_frame = tk.Frame(container, bg=Config.MAIN_BG)
        back_frame.pack(pady=15)
        
        back_link = tk.Label(back_frame, text="← Back to Login", 
                            font=('Segoe UI', 9, 'bold', 'underline'), 
                            fg=Config.ACCENT_CYAN, bg=Config.MAIN_BG, 
                            cursor='hand2')
        back_link.pack()
        back_link.bind('<Button-1>', lambda e: self.show_login_page())
    
    # ==================== VOICE SETUP PAGE ====================
    def show_voice_setup(self):
        self.clear_window()
        
        container = self.create_centered_container(500)
        
        tk.Label(container, text="🎤 Voice Setup", 
                font=('Segoe UI', 28, 'bold'), 
                fg=Config.WHITE, bg=Config.MAIN_BG).pack(pady=(0, 5))
        
        tk.Label(container, text="Set Your Voice Authentication", 
                font=('Segoe UI', 11), 
                fg=Config.ACCENT_CYAN, bg=Config.MAIN_BG).pack(pady=(0, 20))
        
        info_frame = tk.Frame(container, bg=Config.CARD_BG, relief='flat')
        info_frame.pack(pady=20, padx=20, fill='x')
        
        tk.Label(info_frame, text="📋 Instructions:", 
                font=('Segoe UI', 14, 'bold'), 
                fg=Config.WHITE, bg=Config.CARD_BG,
                anchor='w').pack(pady=10, padx=20, fill='x')
        
        instructions = [
            "1. Choose a memorable phrase (3-5 words)",
            "2. Speak clearly into your microphone",
            "3. This phrase will unlock your vault"
        ]
        
        for inst in instructions:
            tk.Label(info_frame, text=inst, 
                    font=('Segoe UI', 10), 
                    fg=Config.TEXT_LIGHT, bg=Config.CARD_BG,
                    anchor='w').pack(pady=5, padx=30, fill='x')
        
        tk.Label(info_frame, text="", bg=Config.CARD_BG).pack(pady=10)
        
        status_label = tk.Label(container, text="Click 'Record' to start", 
                               font=('Segoe UI', 12, 'bold'), 
                               fg=Config.TEXT_LIGHT, bg=Config.MAIN_BG)
        status_label.pack(pady=20)
        
        phrase_label = tk.Label(container, text="", 
                               font=('Segoe UI', 14, 'bold'), 
                               fg=Config.ACCENT_CYAN, bg=Config.MAIN_BG,
                               wraplength=400)
        phrase_label.pack(pady=10)
        
        recorded_phrase = [None]
        
        def on_record_result(success, message, text=None):
            status_label.config(text=message,
                              fg=Config.SUCCESS_GREEN if text else 
                                 Config.ERROR_RED if not success else Config.WARNING_ORANGE)
            if text:
                recorded_phrase[0] = text
                phrase_label.config(text=f'"{text}"')
        
        def record_phrase():
            if not SPEECH_REC_AVAILABLE:
                messagebox.showerror("Error", "Speech recognition not available")
                return
            self.voice_recognizer.record_and_recognize(on_record_result)
        
        def save_phrase():
            if not recorded_phrase[0]:
                messagebox.showerror("Error", "Please record a phrase first")
                return
            
            self.db.update_voice_phrase(self.current_user_id, recorded_phrase[0])
            messagebox.showinfo("Success", "Voice phrase saved!")
            self.show_dashboard()
        
        btn_frame = tk.Frame(container, bg=Config.MAIN_BG)
        btn_frame.pack(pady=25)
        
        record_btn = ModernButton(btn_frame, "Record Phrase", record_phrase,
                                 icon="🎙️", width=200, height=50)
        record_btn.pack(side='left', padx=10)
        
        save_btn = ModernButton(btn_frame, "Save & Continue", save_phrase,
                               icon="✓", width=200, height=50,
                               button_color=Config.SUCCESS_GREEN,
                               hover_color='#66BB6A')
        save_btn.pack(side='left', padx=10)
    
    # ==================== DASHBOARD WITH ENHANCED FILE OPERATIONS ====================
    def show_dashboard(self):
        self.clear_window()
        
        topbar = tk.Frame(self.root, bg=Config.PRIMARY_BLUE, height=70)
        topbar.pack(fill='x', side='top')
        topbar.pack_propagate(False)
        
        user_info = self.db.get_user_info(self.current_user_id)
        username = user_info[1]
        
        tk.Label(topbar, text="🔐 Vault Access Granted", 
                font=('Segoe UI', 20, 'bold'), 
                fg=Config.WHITE, bg=Config.PRIMARY_BLUE).pack(side='left', padx=30, pady=20)
        
        right_controls = tk.Frame(topbar, bg=Config.PRIMARY_BLUE)
        right_controls.pack(side='right', padx=30)
        
        self.vault_music_btn = tk.Label(right_controls, text="🔊", 
                                        font=('Arial', 18), 
                                        fg=Config.WHITE, 
                                        bg=Config.PRIMARY_BLUE, 
                                        cursor='hand2',
                                        padx=8, pady=2)
        self.vault_music_btn.pack(side='left', padx=10)
        self.vault_music_btn.bind('<Button-1>', self.toggle_vault_music)
        self.vault_music_btn.bind('<Enter>', lambda e: self.vault_music_btn.config(bg=Config.DARK_BLUE))
        self.vault_music_btn.bind('<Leave>', lambda e: self.vault_music_btn.config(bg=Config.PRIMARY_BLUE))
        
        user_frame = tk.Frame(right_controls, bg=Config.PRIMARY_BLUE)
        user_frame.pack(side='left', padx=15)
        
        tk.Label(user_frame, text=f"👤 {username}", 
                font=('Segoe UI', 11, 'bold'), 
                fg=Config.WHITE, bg=Config.PRIMARY_BLUE).pack(side='left', padx=10)
        
        logout_btn = tk.Label(user_frame, text="🚪 Logout", 
                             font=('Segoe UI', 10, 'bold'), 
                             fg=Config.ACCENT_CYAN, bg=Config.PRIMARY_BLUE, 
                             cursor='hand2', padx=10, pady=5)
        logout_btn.pack(side='left')
        logout_btn.bind('<Button-1>', lambda e: self.logout())
        logout_btn.bind('<Enter>', lambda e: logout_btn.config(fg=Config.WHITE))
        logout_btn.bind('<Leave>', lambda e: logout_btn.config(fg=Config.ACCENT_CYAN))
        
        content = tk.Frame(self.root, bg=Config.MAIN_BG)
        content.pack(fill='both', expand=True)
        
        action_panel = tk.Frame(content, bg=Config.CARD_BG, relief='flat')
        action_panel.pack(pady=25, padx=40, fill='x')
        
        tk.Label(action_panel, text="📂 Vault Actions", 
                font=('Segoe UI', 18, 'bold'), 
                fg=Config.WHITE, bg=Config.CARD_BG).pack(pady=15, padx=25, anchor='w')
        
        action_frame = tk.Frame(action_panel, bg=Config.CARD_BG)
        action_frame.pack(pady=15, padx=25, fill='x')
        
        add_file_btn = ModernButton(action_frame, "Lock & Move File", 
                                    self.add_file_to_vault,
                                    icon="🔒", width=260, height=65,
                                    bg=Config.CARD_BG)
        add_file_btn.pack(side='left', padx=10)
        
        view_files_btn = ModernButton(action_frame, "View Locked Files", 
                                      self.refresh_files_list,
                                      icon="📋", width=260, height=65,
                                      button_color=Config.SUCCESS_GREEN,
                                      hover_color='#66BB6A',
                                      bg=Config.CARD_BG)
        view_files_btn.pack(side='left', padx=10)
        
        tk.Label(action_panel, text="", bg=Config.CARD_BG).pack(pady=10)
        
        files_panel = tk.Frame(content, bg=Config.CARD_BG, relief='flat')
        files_panel.pack(pady=15, padx=40, fill='both', expand=True)
        
        header_frame = tk.Frame(files_panel, bg=Config.CARD_BG)
        header_frame.pack(fill='x', pady=15, padx=25)
        
        tk.Label(header_frame, text="🗂️ Your Locked Files", 
                font=('Segoe UI', 18, 'bold'), 
                fg=Config.WHITE, bg=Config.CARD_BG).pack(side='left')
        
        self.files_count_label = tk.Label(header_frame, text="", 
                                         font=('Segoe UI', 11), 
                                         fg=Config.TEXT_LIGHT, bg=Config.CARD_BG)
        self.files_count_label.pack(side='left', padx=15)
        
        files_container = tk.Frame(files_panel, bg=Config.CARD_BG)
        files_container.pack(fill='both', expand=True, padx=25, pady=(0, 25))
        
        scrollbar = tk.Scrollbar(files_container)
        scrollbar.pack(side='right', fill='y')
        
        self.files_listbox = tk.Listbox(files_container, 
                                         font=('Consolas', 10),
                                         bg=Config.LIGHT_GRAY, fg=Config.WHITE,
                                         selectbackground=Config.PRIMARY_BLUE,
                                         selectforeground=Config.WHITE,
                                         yscrollcommand=scrollbar.set,
                                         relief='flat', bd=0,
                                         activestyle='none')
        self.files_listbox.pack(side='left', fill='both', expand=True)
        scrollbar.config(command=self.files_listbox.yview)
        
        self.files_listbox.bind('<Double-Button-1>', lambda e: self.unlock_file())
        
        self.refresh_files_list()
    
    def toggle_vault_music(self, event=None):
        """Toggle background music in vault window"""
        is_enabled = self.audio_manager.toggle_music()
        if self.vault_music_btn:
            self.vault_music_btn.config(text="🔊" if is_enabled else "🔇")
        logger.info(f"Vault music {'enabled' if is_enabled else 'muted'}")
    
    def logout(self):
        if messagebox.askyesno("Logout", "Are you sure you want to logout?"):
            self.current_user_id = None
            self.show_login_page()
    
    def refresh_files_list(self):
        self.files_listbox.delete(0, tk.END)
        files = self.db.get_user_files(self.current_user_id)
        
        if not files:
            self.files_listbox.insert(0, "  No files in vault. Lock files to get started!")
            self.files_count_label.config(text="(0 files)")
        else:
            self.files_count_label.config(text=f"({len(files)} files)")
            for file in files:
                file_id, filename, size, added_at = file
                size_mb = size / (1024 * 1024)
                display = f"  [ID: {file_id}]  📄 {filename}  •  {size_mb:.2f} MB  •  {added_at}"
                self.files_listbox.insert(tk.END, display)
    
    def add_file_to_vault(self):
        """Lock file: Encrypt + Move to vault + Delete original"""
        filepath = filedialog.askopenfilename(
            title="Select file to lock and move to vault",
            filetypes=[("All files", "*.*")]
        )
        
        if not filepath:
            return
        
        original_filename = os.path.basename(filepath)
        confirm_msg = (
            f"⚠️  WARNING  ⚠️\n\n"
            f"File: {original_filename}\n\n"
            f"This will:\n"
            f"1. Encrypt the file\n"
            f"2. Move it to secure vault\n"
            f"3. DELETE the original file\n\n"
            f"The file will only be accessible with voice authentication.\n\n"
            f"Continue?"
        )
        
        if not messagebox.askyesno("Confirm File Locking", confirm_msg, icon='warning'):
            logger.info(f"User cancelled file locking: {original_filename}")
            return
        
        try:
            logger.info(f"=== Starting file lock operation for: {original_filename} ===")
            
            user_info = self.db.get_user_info(self.current_user_id)
            encryption_key = user_info[6]
            
            logger.info("Step 1: Reading and encrypting file...")
            encrypted_data = FileEncryption.encrypt_file(filepath, encryption_key)
            logger.info(f"✓ File encrypted successfully ({len(encrypted_data)} bytes)")
            
            timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
            encrypted_filename = f"vault_{self.current_user_id}_{timestamp}_{original_filename}.enc"
            
            temp_encrypted_path = os.path.join(Config.VAULT_FOLDER, f"temp_{encrypted_filename}")
            logger.info(f"Step 2: Writing encrypted data to temporary file...")
            with open(temp_encrypted_path, 'wb') as f:
                f.write(encrypted_data)
            logger.info(f"✓ Encrypted data written to: {temp_encrypted_path}")
            
            logger.info("Step 3: Moving original file to vault...")
            success, vault_path, error_msg = self.file_manager.move_file_to_vault(
                filepath, encrypted_filename
            )
            
            if not success:
                if os.path.exists(temp_encrypted_path):
                    os.remove(temp_encrypted_path)
                raise Exception(f"Failed to move file to vault: {error_msg}")
            
            logger.info(f"✓ File moved to vault: {vault_path}")
            
            if os.path.exists(vault_path):
                os.remove(vault_path)
            os.rename(temp_encrypted_path, vault_path)
            logger.info(f"✓ Encrypted file in place: {vault_path}")
            
            file_size = len(encrypted_data)
            self.db.add_vault_file(
                self.current_user_id, 
                original_filename, 
                encrypted_filename, 
                file_size
            )
            logger.info(f"✓ File record added to database")
            
            logger.info(f"=== File lock operation completed successfully ===")
            logger.info(f"✓ SUCCESS: File '{original_filename}' locked and secured in vault")
            
            self.refresh_files_list()
            
        except Exception as e:
            logger.error(f"Failed to lock file: {str(e)}")
            logger.error(traceback.format_exc())
            messagebox.showerror(
                "Error", 
                f"Failed to lock file:\n\n{str(e)}\n\n"
                f"Your original file remains untouched."
            )
    
    def unlock_file(self):
        """Unlock file: Verify voice, decrypt, restore to original location"""
        selection = self.files_listbox.curselection()
        if not selection:
            messagebox.showwarning("Warning", "Please select a file to unlock")
            return
        
        selected_text = self.files_listbox.get(selection[0])
        
        if "No files in vault" in selected_text:
            return
        
        try:
            file_id = int(selected_text.split('[ID: ')[1].split(']')[0])
            self.verify_and_unlock(file_id)
        except:
            messagebox.showerror("Error", "Invalid file selection")
    
    def verify_and_unlock(self, file_id):
        """Voice verification dialog for unlocking"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Voice Verification Required")
        dialog.geometry("550x500")
        dialog.configure(bg=Config.MAIN_BG)
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.resizable(False, False)
        
        dialog.update_idletasks()
        x = (dialog.winfo_screenwidth() // 2) - (275)
        y = (dialog.winfo_screenheight() // 2) - (250)
        dialog.geometry(f"550x500+{x}+{y}")
        
        header = tk.Frame(dialog, bg=Config.PRIMARY_BLUE, height=80)
        header.pack(fill='x')
        header.pack_propagate(False)
        
        tk.Label(header, text="🔐 Voice Verification", 
                font=('Segoe UI', 22, 'bold'), 
                fg=Config.WHITE, bg=Config.PRIMARY_BLUE).pack(pady=25)
        
        content = tk.Frame(dialog, bg=Config.MAIN_BG)
        content.pack(fill='both', expand=True, padx=30, pady=30)
        
        user_info = self.db.get_user_info(self.current_user_id)
        stored_phrase = user_info[4]
        
        status_label = tk.Label(content, text="Speak your voice phrase to unlock", 
                               font=('Segoe UI', 13, 'bold'), 
                               fg=Config.TEXT_LIGHT, bg=Config.MAIN_BG)
        status_label.pack(pady=20)
        
        indicator = tk.Canvas(content, width=120, height=120, 
                             bg=Config.MAIN_BG, highlightthickness=0)
        indicator.pack(pady=20)
        
        circle = indicator.create_oval(10, 10, 110, 110, 
                                       fill=Config.MEDIUM_GRAY, 
                                       outline=Config.PRIMARY_BLUE, width=4)
        icon = indicator.create_text(60, 60, text="🎤", font=('Arial', 40))
        
        def on_verification_result(success, message, text=None):
            status_label.config(text=message,
                              fg=Config.SUCCESS_GREEN if success and text else 
                                 Config.ERROR_RED if not success else Config.WARNING_ORANGE)
            
            if text:
                if text.lower().strip() == stored_phrase.lower().strip():
                    indicator.itemconfig(circle, fill=Config.SUCCESS_GREEN)
                    status_label.config(text="✅ Verification successful!", 
                                      fg=Config.SUCCESS_GREEN)
                    dialog.after(1000, lambda: [
                        dialog.destroy(), 
                        self.decrypt_and_restore_file(file_id)
                    ])
                else:
                    indicator.itemconfig(circle, fill=Config.ERROR_RED)
                    status_label.config(text="❌ Voice phrase doesn't match!", 
                                      fg=Config.ERROR_RED)
                    logger.warning(f"Voice verification failed for file_id: {file_id}")
                    dialog.after(2000, lambda: [
                        indicator.itemconfig(circle, fill=Config.MEDIUM_GRAY),
                        status_label.config(text="Speak your voice phrase to unlock", 
                                          fg=Config.TEXT_LIGHT)
                    ])
            elif not success:
                indicator.itemconfig(circle, fill=Config.ERROR_RED)
                dialog.after(2000, lambda: [
                    indicator.itemconfig(circle, fill=Config.MEDIUM_GRAY),
                    status_label.config(text="Speak your voice phrase to unlock", 
                                      fg=Config.TEXT_LIGHT)
                ])
            else:
                indicator.itemconfig(circle, fill=Config.WARNING_ORANGE)
        
        def verify_voice():
            if not SPEECH_REC_AVAILABLE:
                messagebox.showerror("Error", "Speech recognition not available")
                return
            
            indicator.itemconfig(circle, fill=Config.ERROR_RED)
            self.voice_recognizer.record_and_recognize(on_verification_result)
        
        btn_frame = tk.Frame(content, bg=Config.MAIN_BG)
        btn_frame.pack(pady=30)
        
        verify_btn = ModernButton(btn_frame, "Verify Voice", verify_voice,
                                 icon="🎙️", width=200, height=50)
        verify_btn.pack(side='left', padx=10)
        
        cancel_btn = ModernButton(btn_frame, "Cancel", dialog.destroy,
                                 icon="✕", width=150, height=50,
                                 button_color=Config.DARK_GRAY,
                                 hover_color='#888888')
        cancel_btn.pack(side='left', padx=10)
    
    def decrypt_and_restore_file(self, file_id):
        """Decrypt file and let user choose restore location"""
        try:
            logger.info(f"=== Starting file unlock operation for file_id: {file_id} ===")
            
            file_info = self.db.get_file_info(file_id)
            if not file_info:
                raise Exception("File record not found in database")
            
            original_filename = file_info[2]
            encrypted_filename = file_info[3]
            
            logger.info(f"File to unlock: {original_filename}")
            logger.info(f"Encrypted filename: {encrypted_filename}")
            
            user_info = self.db.get_user_info(self.current_user_id)
            encryption_key = user_info[6]
            
            vault_path = self.file_manager.get_vault_file_path(encrypted_filename)
            
            if not os.path.exists(vault_path):
                raise Exception(f"Encrypted file not found in vault: {vault_path}")
            
            logger.info("Step 1: Reading encrypted file from vault...")
            with open(vault_path, 'rb') as f:
                encrypted_data = f.read()
            logger.info(f"✓ Encrypted data read ({len(encrypted_data)} bytes)")
            
            logger.info("Step 2: Decrypting file...")
            decrypted_data = FileEncryption.decrypt_file(encrypted_data, encryption_key)
            logger.info(f"✓ File decrypted successfully ({len(decrypted_data)} bytes)")
            
            logger.info("Step 3: Prompting user for restore location...")
            restore_path = filedialog.asksaveasfilename(
                title="Choose where to save unlocked file",
                initialfile=original_filename,
                defaultextension=os.path.splitext(original_filename)[1],
                filetypes=[("All files", "*.*")]
            )
            
            if not restore_path:
                logger.info("User cancelled file restoration - file remains in vault")
                messagebox.showinfo(
                    "Cancelled",
                    "File unlock cancelled.\n\nYour file remains safely locked in the vault."
                )
                return
            
            logger.info(f"User selected restore location: {restore_path}")
            
            logger.info(f"Step 4: Writing decrypted file to: {restore_path}")
            with open(restore_path, 'wb') as f:
                f.write(decrypted_data)
            logger.info(f"✓ File written to restore location")
            
            if not os.path.exists(restore_path):
                raise Exception("File restoration verification failed")
            
            logger.info(f"✓ File restoration verified")
            
            logger.info("Step 5: Removing file from vault...")
            success, error_msg = self.file_manager.secure_delete_from_vault(encrypted_filename)
            
            if success:
                self.db.delete_vault_file(file_id)
                logger.info(f"✓ File removed from vault and database")
                logger.info(f"✓✓ File successfully unlocked and restored to: {restore_path}")
            else:
                logger.warning(f"Failed to delete vault copy: {error_msg}")
            
            logger.info(f"=== File unlock operation completed successfully ===")
            
            self.refresh_files_list()
            
        except Exception as e:
            logger.error(f"Failed to unlock and restore file: {str(e)}")
            logger.error(traceback.format_exc())
            messagebox.showerror(
                "Unlock Failed",
                f"❌ Failed to unlock file:\n\n{str(e)}\n\n"
                f"Your file remains safely locked in the vault."
            )
    
    def on_closing(self):
        if messagebox.askyesno("Exit", "Are you sure you want to exit?"):
            try:
                self.db.close()
                if PYGAME_AVAILABLE:
                    pygame.mixer.quit()
                logger.info("Application closed normally")
            except:
                pass
            self.root.quit()
            self.root.destroy()
            sys.exit(0)
    
    def run(self):
        self.root.mainloop()

# ==================== ENTRY POINT ====================
if __name__ == "__main__":
    try:
        logger.info("=" * 60)
        logger.info("Voice-Locked Vault Application Starting...")
        logger.info("=" * 60)
        app = VoiceLockedVault()
        app.run()
    except KeyboardInterrupt:
        logger.info("Application terminated by user")
        sys.exit(0)
    except Exception as e:
        logger.critical(f"Critical application error: {e}")
        logger.critical(traceback.format_exc())
        messagebox.showerror("Critical Error", f"Application error:\n{str(e)}")
        sys.exit(1)