import os
import hashlib
import shutil
import tempfile
import zlib
import glob
from datetime import datetime
from constants import SAVE_FILE_HEADER_LENGTH, BACKUP_FILE_PATTERN, BACKUP_MAX_COUNT, BACKUP_MAPS_SUFFIX, ERROR_DECOMPRESS_SAVE, WARNING_DECOMPRESSED_SIZE_MISMATCH, WARNING_COMPRESSED_SIZE_MISMATCH, WARNING_MISSING_SSLVALUE, WARNING_MISSING_FIELD, WARNING_MONEY_NOT_NUMERIC, WARNING_XP_NOT_NUMERIC, WARNING_LOCKED_TRUCKS_NOT_LIST, WARNING_UNLOCKED_TRUCKS_NOT_DICT, WARNING_MD5_MISMATCH
SSF1_MAGIC = b'SSF1'
HAS_LZ4 = False
try:
    import lz4.block
    HAS_LZ4 = True
except ImportError:
    pass
KNOWN_XOR_KEYS = ['xyza7891RSDHQHkL5qmahaeIeuskznqq', 'Vb/wAIVKBp0o5KYSDET+u8sO34cvPklMDdZjwM5PL/s', 'fc9b0a69cdf84f05986fa55d0a021fe2', 'p-lr5skj4xzpnnpudv6xrtlfdgpbgcnq', 'p-szbyr7lpfj5b7zrcaptmu3kzcbhnw2', '9c9b20fe5dac4aa7b3640179ad491dbc']
DEFAULT_SSF1_CHUNK_SIZE = 1024 * 1024

def _xor_skip_decode(data, key):
    key_bytes = key.encode('utf-8') if isinstance(key, str) else key
    if not key_bytes:
        return data
    result = bytearray(len(data))
    for i in range(len(data)):
        result[i] = data[i] ^ key_bytes[i % len(key_bytes)]
    return bytes(result)

def _xor_skip_encode(data, key):
    return _xor_skip_decode(data, key)


def atomic_write_bytes(path, data):
    """Write ``data`` to ``path`` via a unique temp file in the same folder, fsync, then os.replace.

    The target is either fully replaced or left untouched; the temp file is removed on failure.
    """
    folder = os.path.dirname(os.path.abspath(path))
    fd, tmp_path = tempfile.mkstemp(prefix='.' + os.path.basename(path) + '.', suffix='.tmp', dir=folder)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
    except BaseException:
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        raise


def _durable_copy_new(src, dst):
    """Copy ``src`` to the new file ``dst`` durably (temp file in the target folder, fsync,
    os.replace). Refuses to overwrite: raises FileExistsError if ``dst`` already exists."""
    if os.path.lexists(dst):
        raise FileExistsError(f'Backup already exists, not overwriting: {dst}')
    with open(src, 'rb') as f:
        data = f.read()
    atomic_write_bytes(dst, data)


class SaveCodec:

    def __init__(self, xor_key=None):
        self._xor_key = xor_key
        self._decode_warnings = []
        self._detected_encoding = None
        self._detected_chunk_size = None

    def compute_md5_hex(self, data):
        return hashlib.md5(data).hexdigest()

    def try_decompress_zlib_block(self, data, start_offset=0):
        avail = len(data) - start_offset
        if avail < 8:
            return None
        uncomp_size = int.from_bytes(data[start_offset:start_offset + 4], 'little')
        comp_size = int.from_bytes(data[start_offset + 4:start_offset + 8], 'little')
        if avail < comp_size + 8:
            return None
        if comp_size < 6:
            return None
        try:
            decompressed = zlib.decompress(data[start_offset + 8:start_offset + 8 + comp_size], wbits=15)
        except zlib.error:
            return None
        return {'uncompressed_size': uncomp_size, 'compressed_size': comp_size, 'decompressed_bytes': decompressed}

    def _try_legacy_zlib_blocks(self, file_content):
        if len(file_content) < SAVE_FILE_HEADER_LENGTH + 8:
            return None
        if file_content[0:4] != SSF1_MAGIC:
            return None
        compressed_view = memoryview(file_content)[SAVE_FILE_HEADER_LENGTH:]
        offset = 0
        decompressed_data = bytearray()
        total_comp = int.from_bytes(file_content[4:8], 'little')
        total_uncomp = int.from_bytes(file_content[12:16], 'little')
        processed = 0
        block_sizes = []
        while processed < total_comp and offset + 8 <= len(compressed_view):
            result = self.try_decompress_zlib_block(compressed_view, offset)
            if result is None:
                return None
            actual_block_len = len(result['decompressed_bytes'])
            if result['uncompressed_size'] and actual_block_len != result['uncompressed_size']:
                self._decode_warnings.append(
                    WARNING_DECOMPRESSED_SIZE_MISMATCH.format(actual=actual_block_len, expected=result['uncompressed_size'])
                )
            decompressed_data.extend(result['decompressed_bytes'])
            block_sizes.append(actual_block_len)
            processed += result['compressed_size'] + 8
            offset += result['compressed_size'] + 8
        if not block_sizes:
            return None
        self._detected_chunk_size = block_sizes[0] if len(block_sizes) > 1 else None
        if len(decompressed_data) != total_uncomp:
            self._decode_warnings.append(WARNING_DECOMPRESSED_SIZE_MISMATCH.format(actual=len(decompressed_data), expected=total_uncomp))
        if processed != total_comp:
            self._decode_warnings.append(WARNING_COMPRESSED_SIZE_MISMATCH.format(actual=processed, expected=total_comp))
        return bytes(decompressed_data)

    def _try_direct_zlib(self, data):
        try:
            return zlib.decompress(data, wbits=15)
        except zlib.error:
            pass
        try:
            return zlib.decompress(data, wbits=-15)
        except zlib.error:
            pass
        try:
            return zlib.decompress(data, wbits=15 + 16)
        except zlib.error:
            pass
        return None

    def _try_lz4(self, data):
        if not HAS_LZ4:
            return None
        try:
            if len(data) < 4:
                return None
            uncomp_size = int.from_bytes(data[0:4], 'little')
            return lz4.block.decompress(data[4:], uncompressed_size=uncomp_size)
        except Exception:
            pass
        try:
            return lz4.block.decompress(data)
        except Exception:
            pass
        return None

    def _try_xor_skip_zlib(self, data, key):
        try:
            decoded = _xor_skip_decode(data, key)
            return self._try_direct_zlib(decoded)
        except Exception:
            return None

    def _try_xor_skip_lz4(self, data, key):
        if not HAS_LZ4:
            return None
        try:
            decoded = _xor_skip_decode(data, key)
            return self._try_lz4(decoded)
        except Exception:
            return None

    def _detect_and_decode(self, file_content):
        self._detected_encoding = None
        result = self._try_legacy_zlib_blocks(file_content)
        if result is not None:
            self._detected_encoding = 'legacy_zlib_blocks'
            return (file_content[:SAVE_FILE_HEADER_LENGTH], result)
        result = self._try_direct_zlib(file_content)
        if result is not None:
            self._detected_encoding = 'zlib'
            return (file_content, result)
        result = self._try_lz4(file_content)
        if result is not None:
            self._detected_encoding = 'lz4'
            return (file_content, result)
        for key in self._get_xor_keys():
            result = self._try_xor_skip_zlib(file_content, key)
            if result is not None:
                self._detected_encoding = 'deflateXorSkip'
                self._detected_xor_key = key
                return (file_content, result)
        for key in self._get_xor_keys():
            result = self._try_xor_skip_lz4(file_content, key)
            if result is not None:
                self._detected_encoding = 'lz4XorSkip'
                self._detected_xor_key = key
                return (file_content, result)
        return (file_content, None)

    def _get_xor_keys(self):
        keys = []
        if self._xor_key:
            keys.append(self._xor_key)
        keys.extend(KNOWN_XOR_KEYS)
        seen = set()
        unique = []
        for k in keys:
            if k not in seen:
                seen.add(k)
                unique.append(k)
        return unique

    def decode_file(self, file_path):
        self._decode_warnings = []
        self._detected_encoding = None
        self._detected_xor_key = None
        self._detected_chunk_size = None
        try:
            with open(file_path, 'rb') as f:
                file_content = f.read()
        except Exception as e:
            raise Exception(f'Error reading file {file_path}: {e}')
        header, decompressed = self._detect_and_decode(file_content)
        if decompressed is None:
            if file_content[0:4] == SSF1_MAGIC:
                raise Exception("File has an 'SSF1' save header but its compressed blocks could not be read — the file is truncated or corrupted.")
            raise Exception("Not a RoadCraft save file: missing 'SSF1' header (found {magic!r}) and no other known encoding matched (tried zlib, LZ4, deflateXorSkip).".format(magic=bytes(file_content[0:4])))
        if self._detected_encoding == 'legacy_zlib_blocks' and len(file_content) >= SAVE_FILE_HEADER_LENGTH:
            stored_md5 = file_content[20:52].decode('ascii', errors='replace').strip()
            if stored_md5 and self.compute_md5_hex(file_content[SAVE_FILE_HEADER_LENGTH:]) != stored_md5:
                self._decode_warnings.append(WARNING_MD5_MISMATCH)
        return (header, decompressed)

    def encode_file(self, header, decompressed_bytes, output_path):
        if not decompressed_bytes:
            raise Exception(ERROR_DECOMPRESS_SAVE)
        encoding = self._detected_encoding or 'legacy_zlib_blocks'
        if encoding == 'legacy_zlib_blocks':
            if len(header) < SAVE_FILE_HEADER_LENGTH:
                raise Exception('Invalid header: {actual} bytes (expected at least {expected})'.format(actual=len(header), expected=SAVE_FILE_HEADER_LENGTH))
            chunk_size = self._detected_chunk_size
            if not (chunk_size and chunk_size > 0) and len(decompressed_bytes) > DEFAULT_SSF1_CHUNK_SIZE:
                chunk_size = DEFAULT_SSF1_CHUNK_SIZE
            if chunk_size and chunk_size > 0:
                chunks = [decompressed_bytes[i:i + chunk_size] for i in range(0, len(decompressed_bytes), chunk_size)]
            else:
                chunks = [decompressed_bytes]
            block_parts = []
            for chunk in chunks:
                new_compressed = zlib.compress(chunk, level=zlib.Z_DEFAULT_COMPRESSION, wbits=15)
                block_parts.append(len(chunk).to_bytes(4, 'little') + len(new_compressed).to_bytes(4, 'little') + new_compressed)
            zlib_blocks = b''.join(block_parts)
            magic = header[0:4]
            unk_8_12 = header[8:12]
            unk_16_20 = header[16:20]
            unk_52 = header[52:53]
            total_comp_bytes = len(zlib_blocks).to_bytes(4, 'little')
            total_uncomp_bytes = len(decompressed_bytes).to_bytes(4, 'little')
            md5 = self.compute_md5_hex(zlib_blocks).encode('ascii')
            final_header = magic + total_comp_bytes + unk_8_12 + total_uncomp_bytes + unk_16_20 + md5 + unk_52
            final_data = final_header + zlib_blocks
        elif encoding == 'zlib':
            final_data = zlib.compress(decompressed_bytes, level=zlib.Z_DEFAULT_COMPRESSION)
        elif encoding == 'lz4':
            if not HAS_LZ4:
                raise Exception('LZ4 encoding required but lz4 package not installed.')
            compressed = lz4.block.compress(decompressed_bytes)
            final_data = len(decompressed_bytes).to_bytes(4, 'little') + compressed
        elif encoding == 'deflateXorSkip':
            key = getattr(self, '_detected_xor_key', None) or self._xor_key or KNOWN_XOR_KEYS[0]
            compressed = zlib.compress(decompressed_bytes, level=zlib.Z_DEFAULT_COMPRESSION)
            final_data = _xor_skip_encode(compressed, key)
        elif encoding == 'lz4XorSkip':
            if not HAS_LZ4:
                raise Exception('LZ4 encoding required but lz4 package not installed.')
            key = getattr(self, '_detected_xor_key', None) or self._xor_key or KNOWN_XOR_KEYS[0]
            compressed = lz4.block.compress(decompressed_bytes)
            frame = len(decompressed_bytes).to_bytes(4, 'little') + compressed
            final_data = _xor_skip_encode(frame, key)
        else:
            raise Exception(f'Unknown encoding: {encoding}')
        atomic_write_bytes(output_path, final_data)
        return True

    def create_backup(self, save_path, backup_dir=None):
        if backup_dir is None:
            backup_dir = os.path.dirname(save_path)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        backup_name = BACKUP_FILE_PATTERN.format(timestamp=timestamp)
        backup_path = os.path.join(backup_dir, backup_name)
        _durable_copy_new(save_path, backup_path)
        return backup_path

    def backup_map_files(self, backup_path, file_paths):
        """Copy per-map files next to a CompleteSave backup, into '<backup>_maps'."""
        maps_dir = backup_path + BACKUP_MAPS_SUFFIX
        os.makedirs(maps_dir, exist_ok=True)
        for path in file_paths:
            _durable_copy_new(path, os.path.join(maps_dir, os.path.basename(path)))
        return maps_dir

    def cleanup_old_backups(self, backup_dir, max_backups=BACKUP_MAX_COUNT):
        """Keep the newest ``max_backups`` backups plus the oldest one.

        The oldest backup is usually the save as it was before the first edit, so rotation
        never deletes it (at most ``max_backups + 1`` backups are kept).
        """
        pattern = os.path.join(backup_dir, BACKUP_FILE_PATTERN.replace('{timestamp}', '*'))
        backups = glob.glob(pattern)
        max_backups = max(1, int(max_backups or 1))
        if len(backups) > max_backups + 1:
            backups.sort(key=os.path.basename)
            for bf in backups[1:-max_backups]:
                try:
                    os.remove(bf)
                except OSError:
                    pass
                maps_dir = bf + BACKUP_MAPS_SUFFIX
                if os.path.isdir(maps_dir):
                    shutil.rmtree(maps_dir, ignore_errors=True)

    def validate_save_data(self, data):
        warnings = []
        if 'SslValue' not in data:
            warnings.append(WARNING_MISSING_SSLVALUE)
            return warnings
        sv = data['SslValue']
        for field in ['money', 'xp', 'lockedTrucks', 'unlockedTrucks']:
            if field not in sv:
                warnings.append(WARNING_MISSING_FIELD.format(field=field))
        if 'money' in sv and (not isinstance(sv['money'], (int, float))):
            warnings.append(WARNING_MONEY_NOT_NUMERIC)
        if 'xp' in sv and (not isinstance(sv['xp'], (int, float))):
            warnings.append(WARNING_XP_NOT_NUMERIC)
        if 'lockedTrucks' in sv and (not isinstance(sv['lockedTrucks'], list)):
            warnings.append(WARNING_LOCKED_TRUCKS_NOT_LIST)
        if 'unlockedTrucks' in sv and (not isinstance(sv['unlockedTrucks'], dict)):
            warnings.append(WARNING_UNLOCKED_TRUCKS_NOT_DICT)
        return warnings
