"""edge_pipeline 테스트. 이미지 파일은 임시 폴더에만 만든다."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

import edge_pipeline as pipeline


def run_main(arguments: list[str]) -> tuple[int, str]:
    with contextlib.redirect_stdout(io.StringIO()) as output, contextlib.redirect_stderr(io.StringIO()):
        code = pipeline.main(arguments)
    return code, output.getvalue()


class PipelineTest(unittest.TestCase):
    def test_lecture_pipeline(self):
        with tempfile.TemporaryDirectory() as folder:
            code, output = run_main(["run", "--output", folder])
            self.assertEqual(code, 0)
            self.assertIn("크기: 741 x 500, 채널: 3", output)   # 본문 18절의 출력과 같은 형식
            names = sorted(path.name for path in Path(folder).iterdir())
            self.assertEqual(names, ["00_source.png", "01_gray.png", "02_smooth.png", "03_edges.png"])
            edges = pipeline.load_image(Path(folder) / "03_edges.png")   # 흑백 PNG도 3채널로 읽힌다
            self.assertEqual(edges.shape, (500, 741, 3))

    def test_steps_keep_shape_and_edges_are_binary(self):
        result = pipeline.run_pipeline(pipeline.scene.noisy_scene(), 5, 85, 170)
        for array in (result.gray, result.smoothed, result.edges):
            self.assertEqual((array.shape, array.dtype), ((500, 741), np.uint8))
        self.assertTrue(set(np.unique(result.edges)) <= {0, 255})
        self.assertGreater(result.edge_pixels, 0)
        self.assertTrue(np.array_equal(result.smoothed, cv2.GaussianBlur(result.gray, (5, 5), 0)))
        self.assertTrue(np.array_equal(result.edges, cv2.Canny(result.smoothed, 85, 170)))   # 블러한 배열에서 에지를 찾는다

    def test_stronger_blur_and_higher_thresholds_keep_fewer_edges(self):
        counts = pipeline.edge_counts(pipeline.scene.noisy_scene())
        self.assertGreater(counts[(0, (50, 100))], counts[(9, (150, 300))] * 5)
        for blur in pipeline.SWEEP_BLURS:
            self.assertGreaterEqual(counts[(blur, (50, 100))], counts[(blur, (150, 300))])

    def test_fixed_threshold_depends_on_lighting(self):
        results = {result.scale: result for result in pipeline.lighting_results()}
        self.assertEqual(results[0.6].fixed_split, (False, False))   # 어두우면 하늘도 검정
        self.assertEqual(results[1.0].fixed_split, (True, False))
        self.assertEqual(results[1.4].fixed_split, (True, True))     # 밝으면 땅도 흰색
        for result in results.values():
            self.assertEqual(result.otsu_split, (True, False))       # Otsu는 기준을 다시 고른다
        self.assertLess(results[0.6].edge_pixels, results[1.4].edge_pixels)

    def test_gray_loses_color(self):
        text = pipeline.format_color()
        self.assertIn("흑백: 차체 88, 표지 88: 차이 0", text)
        self.assertIn("차체 255, 표지 0", text)

    def test_morphology(self):
        five = {summary.name: summary for summary in pipeline.morphology_summaries(5)}
        nine = {summary.name: summary for summary in pipeline.morphology_summaries(9)}
        self.assertEqual(five["clean mask"].regions, 1)
        self.assertGreater(five["noisy mask"].regions, 1000)
        self.assertEqual(five["opening"].regions, 1)                      # 바깥의 흰 점이 사라진다
        self.assertLess(five["closing"].missing_pixels, five["noisy mask"].missing_pixels)   # 구멍이 메워진다
        self.assertGreater(nine["opening"].missing_pixels, five["opening"].missing_pixels)   # 큰 커널은 더 많이 깎는다
        with self.assertRaises(ValueError):
            pipeline.morphology_summaries(4)


class ImageInputTest(unittest.TestCase):
    def test_round_trip_with_korean_folder_name(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "한글 폴더" / "장면.png"
            path.parent.mkdir()
            pipeline.save_png(path, pipeline.scene.clean_scene())
            self.assertTrue(np.array_equal(pipeline.load_image(path), pipeline.scene.clean_scene()))
            code, output = run_main(["sweep", "--image", str(path)])
            self.assertEqual(code, 0)

    def test_bad_inputs_are_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            text_file = Path(folder) / "note.png"
            text_file.write_text("not an image", encoding="utf-8")
            empty_file = Path(folder) / "empty.png"
            empty_file.write_bytes(b"")
            tall = Path(folder) / "tall.png"
            pipeline.save_png(tall, np.zeros((pipeline.MAX_SIDE_PIXELS + 1, 1), dtype=np.uint8))
            for path in (Path(folder) / "missing.png", text_file, empty_file, tall):
                with self.assertRaises(ValueError, msg=path.name):
                    pipeline.load_image(path)
            small = Path(folder) / "small.png"
            pipeline.save_png(small, np.zeros((10, 10), dtype=np.uint8))
            with mock.patch.object(pipeline, "MAX_IMAGE_BYTES", 10), self.assertRaises(ValueError):
                pipeline.load_image(small)

    def test_bad_options_create_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "outputs"
            self.assertEqual(run_main(["run", "--blur", "4", "--output", str(output)])[0], 2)
            self.assertEqual(run_main(["run", "--low", "200", "--high", "100", "--output", str(output)])[0], 2)
            self.assertEqual(run_main(["run", "--image", str(Path(folder) / "none.png"), "--output", str(output)])[0], 2)
            self.assertFalse(output.exists())
        self.assertEqual(run_main(["morphology", "--kernel", "4"])[0], 2)

    def test_reports(self):
        for command in (["lighting"], ["color"], ["morphology"], ["sweep"]):
            code, output = run_main(command)
            self.assertEqual(code, 0, command)
            self.assertTrue(output.strip(), command)


if __name__ == "__main__":
    unittest.main()
