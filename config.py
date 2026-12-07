import os
import json
import sys
import tempfile
from constants import CONFIG_DIR_NAME, CONFIG_FILE_NAME, BACKUP_MAX_COUNT
from style import StyleManager

class Config:
    DEFAULTS = {'window_geometry': f'{StyleManager.DEFAULT_WINDOW_SIZE[0]}x{StyleManager.DEFAULT_WINDOW_SIZE[1]}', 'auto_backup': True, 'backup_count': BACKUP_MAX_COUNT, 'backup_folder': '', 'theme': 'dark', 'xor_key': '', 'force_encoding': ''}

    def __init__(self):
        self.config_dir = os.path.join(os.path.expanduser('~'), CONFIG_DIR_NAME)
        self.config_file = os.path.join(self.config_dir, CONFIG_FILE_NAME)
        self.default_config = self.DEFAULTS.copy()
        self._load_error = None
        self.config = self.load_config()

    def load_config(self):
        os.makedirs(self.config_dir, exist_ok=True)
        config = self.default_config.copy()
        if os.path.isfile(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    loaded = json.load(f)
                    if isinstance(loaded, dict):
                        config.update(loaded)
            except Exception as e:
                self._load_error = str(e)
        return config

    def save_config(self):
        # Atomic: write a temp file next to the config, fsync, then os.replace, so a crash or
        # a failed json.dump can never leave a truncated config behind.
        tmp_path = None
        try:
            folder = os.path.dirname(os.path.abspath(self.config_file))
            fd, tmp_path = tempfile.mkstemp(prefix='.' + os.path.basename(self.config_file) + '.', suffix='.tmp', dir=folder)
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, self.config_file)
            tmp_path = None
        except Exception as e:
            sys.stderr.write(f'Config save failed: {e}\n')
        finally:
            if tmp_path is not None:
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

    def get(self, key, default=None):
        return self.config.get(key, self.default_config.get(key, default))

    def set(self, key, value):
        self.config[key] = value
