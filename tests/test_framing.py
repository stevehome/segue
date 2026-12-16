import re
import subprocess

import cv2
import numpy as np
import pytest

from segue import framing as F


def test_probe_reads_size_and_duration(clip):
    w, h, d = F.probe(clip)
    assert (w, h) == (640, 360) and d == pytest.approx(3.0, abs=0.1)


def test_scene_cut_is_found_where_the_footage_changes(cut_clip):
    cuts = F.scene_cuts(cut_clip, 0, 4)
    assert len(cuts) == 1 and cuts[0] == pytest.approx(2.0, abs=0.1)


def test_hard_cuts_always_start_a_shot():
    shots = F.plan_shots(20.0, [10.0], hard_cuts=[3.5])
    assert 3.5 in [a for a, _, _ in shots]


def test_zoom_off_still_splits_at_hard_cuts():
    assert F.plan_shots(10.0, [], mode="off", hard_cuts=[4.0]) == [(0.0, 4.0, 1.0), (4.0, 10.0, 1.0)]


def test_long_stretches_are_broken_up():
    shots = F.plan_shots(30.0, [])
    assert all(b - a <= 7.1 for a, b, _ in shots)


def test_shot_centre_follows_the_face_in_each_shot():
    faces = [(t / 2, 0.3, 0.4, 0.2) for t in range(0, 10)] + [(t / 2, 0.7, 0.5, 0.2) for t in range(10, 20)]
    left, right = F.shot_centres([(0, 5, 1.0), (5, 10, 1.0)], faces)
    assert left[0] == pytest.approx(0.3) and right[0] == pytest.approx(0.7)


def test_focus_overrides_faces():
    assert F.shot_centres([(0, 5, 1.0)], [(1, 0.3, 0.4, 0.2), (2, 0.3, 0.4, 0.2)], focus=(0.6, 0.4)) == [(0.6, 0.4)]


def test_without_faces_the_centre_is_used():
    assert F.shot_centres([(0, 5, 1.0)], []) == [(0.5, 0.38)]


def test_smooth_framer_eases_between_shots_and_stays_inside():
    f = F.Framer(1920, 1080, 1080, 1350, [(0, 4, 1.0), (4, 8, 1.5)], [(0.3, 0.4), (0.7, 0.4)], "smooth")
    widths = [f.window(4 + k * 0.05)[2] for k in range(10)]
    assert widths == sorted(widths, reverse=True)
    for t in (0, 3.9, 4.0, 4.2, 7.9):
        x, y, w, h = f.window(t)
        assert x >= 0 and y >= 0 and x + w <= 1920 + 1e-6 and y + h <= 1080 + 1e-6


def test_find_faces_reports_position_and_size(clip, monkeypatch):
    monkeypatch.setattr(F, "_detector", lambda w, h: (lambda frame: [(10, 20, 50, 60)]))
    faces = F.find_faces(clip, 0, 2, fps=2.0, width=480)
    assert len(faces) == 4
    t, cx, cy, size = faces[1]
    assert t == 0.5 and cx == pytest.approx(35 / 480) and cy == pytest.approx(50 / 270)


def test_find_faces_without_a_detector_is_empty(clip, monkeypatch):
    monkeypatch.setattr(F, "_detector", lambda w, h: None)
    assert F.find_faces(clip, 0, 2) == []


def offline(monkeypatch, tmp_path, write=None):
    """Point the cache at a temp home and make the model download fail, or write `write`."""
    def retrieve(url, dest, hook=None):
        if write is None:
            raise OSError("offline")
        open(dest, "wb").write(write)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr("urllib.request.urlretrieve", retrieve)


def test_offline_falls_back_to_the_haar_detector_and_says_so(tmp_path, monkeypatch, capsys):
    offline(monkeypatch, tmp_path)
    detect = F._detector(480, 270)
    assert detect(np.zeros((270, 480, 3), np.uint8)) == []
    assert "couldn't get the face model (offline); using OpenCV's basic face finder" in capsys.readouterr().err


def test_a_corrupt_model_download_is_not_used_and_says_so(tmp_path, monkeypatch, capsys):
    offline(monkeypatch, tmp_path, write=b"junk")
    assert F._detector(480, 270) is not None
    assert "failed its checksum" in capsys.readouterr().err


def test_with_no_face_finder_at_all_it_says_so(tmp_path, monkeypatch, capsys):
    offline(monkeypatch, tmp_path)
    monkeypatch.delattr(cv2, "CascadeClassifier", raising=False)
    assert F._detector(480, 270) is None
    assert "no face finder" in capsys.readouterr().err


def test_sharpness_prefers_detail_over_blur():
    rng = np.random.default_rng(0)
    sharp = rng.integers(0, 255, (60, 60, 3), dtype=np.uint8)
    assert F._sharpness(sharp, (0, 0, 60, 60)) > F._sharpness(np.full((60, 60, 3), 128, np.uint8), (0, 0, 60, 60))
    assert F._sharpness(sharp, (100, 100, 10, 10)) == 0.0


def test_the_face_model_url_is_pinned_to_a_commit():
    assert "/raw/main/" not in F.YUNET_URL
    assert re.search(r"/raw/[0-9a-f]{40}/", F.YUNET_URL)


@pytest.mark.parametrize("degrees, size", [(90, (360, 640)), (-90, (360, 640)), (180, (640, 360))])
def test_rotation_swaps_width_and_height(clip, tmp_path, degrees, size):
    rotated = str(tmp_path / "rotated.mp4")
    subprocess.run([F.FF.exe(), "-v", "error", "-display_rotation", str(degrees), "-i", clip, "-c", "copy", rotated],
                   check=True)
    assert F.probe(rotated)[:2] == size


def test_a_file_that_is_not_a_video_is_explained(tmp_path):
    notes = tmp_path / "notes.txt"
    notes.write_text("not a video")
    with pytest.raises(SystemExit, match="Can't read .*notes.txt as a video"):
        F.probe(str(notes))
