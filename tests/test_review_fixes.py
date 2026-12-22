"""Tests for deep-review fixes: numeric match, case, symlinks, mode, exit code."""

import os
import sys
from unittest.mock import patch

import pytest
from astropy.io import fits

from ap_preserve_header import preserve_headers as ph


@pytest.mark.parametrize(
    "current,wanted,expected",
    [
        ("5", "5", True),
        ("5", "5.0", True),
        ("5", "6", False),
        ("a", "5", False),
        (None, "5", False),
    ],
)
def test_values_match(current, wanted, expected):
    assert ph.values_match(current, wanted) is expected


def test_numeric_card_not_rewritten_as_string(temp_dir):
    path = temp_dir / "GAIN_100.0.fits"
    hdu = fits.PrimaryHDU()
    hdu.header["GAIN"] = 100
    hdu.writeto(path)
    ph.preserve_headers(str(temp_dir), include_headers=["GAIN"], quiet=True)
    assert fits.getheader(path)["GAIN"] == 100


def test_mixed_case_extension_found(temp_dir):
    path = temp_dir / "CAMERA_x.Fits"
    fits.PrimaryHDU().writeto(path)
    ph.preserve_headers(str(temp_dir), include_headers=["CAMERA"], quiet=True)
    assert "CAMERA" in fits.getheader(path)


@pytest.mark.skipif(sys.platform == "win32", reason="symlinks need privileges")
def test_symlink_skipped(temp_dir):
    outside = temp_dir / "outside"
    outside.mkdir()
    target = outside / "t.fits"
    fits.PrimaryHDU().writeto(target)
    root = temp_dir / "root"
    root.mkdir()
    (root / "CAMERA_x.fits").symlink_to(target)
    ph.preserve_headers(str(root), include_headers=["CAMERA"], quiet=True)
    assert "CAMERA" not in fits.getheader(target)


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX modes")
def test_xisf_keeps_mode(temp_dir, sample_xisf_file):
    os.chmod(sample_xisf_file, 0o664)
    ph.apply_xisf_changes(sample_xisf_file, {"FOO": "x"}, [])
    assert sample_xisf_file.stat().st_mode & 0o777 == 0o664


def test_preserve_headers_returns_failed_count(temp_dir):
    (temp_dir / "CAMERA_x.fits").write_text("not fits")
    assert (
        ph.preserve_headers(str(temp_dir), include_headers=["CAMERA"], quiet=True) == 1
    )


def test_main_exits_error_on_failures():
    with patch("sys.argv", ["x", "/root", "--include", "CAMERA"]):
        with patch.object(ph, "preserve_headers", return_value=2):
            with pytest.raises(SystemExit) as exc:
                ph.main()
    assert exc.value.code == ph.EXIT_ERROR
