"""The detector: a picture goes in, labelled boxes come out.

Another kind of model needs a class with `size`, `labels` and `find(frame, confidence, overlap)`.
"""
import ast
import os
from collections import namedtuple

# x, y is the middle of the box. All four are fractions of the picture.
Detection = namedtuple("Detection", "label confidence x y w h")


class DetectorError(Exception):
    """Could not be set up. The message is shown to the user."""


class YoloDetector:
    """Any YOLO model exported to ONNX (v5, v8, v10, v11 and later layouts)."""

    def __init__(self, opts):
        name = os.path.basename(opts["model"])
        path = os.path.join(opts["model_dir"], name)
        if not name:
            raise DetectorError("Choose a model file first.")
        if not os.path.isfile(path):
            raise DetectorError("%s is not in the models folder." % name)
        try:
            import numpy
            import onnxruntime as ort
        except ImportError:
            raise DetectorError("YOLO needs the AI add-on. Close Diamond Bee and run "
                                '"Install AI add-on.bat".') from None
        self.np = numpy
        self.session = self._open(ort, path, opts["device"])
        inp = self.session.get_inputs()[0]
        if len(inp.shape) != 4:
            raise DetectorError("%s does not take pictures, so it cannot be used." % name)
        self.input, self.half = inp.name, "float16" in inp.type
        h, w = (s if isinstance(s, int) and s > 0 else 640 for s in inp.shape[2:])
        self.in_w, self.in_h, self.size = w, h, min(w, h)
        self.labels = self._names(path)
        self.on = self.session.get_providers()[0].replace("ExecutionProvider", "")

    @staticmethod
    def _open(ort, path, device):
        have = ort.get_available_providers()
        gpu = [p for p in ("CUDAExecutionProvider", "DmlExecutionProvider") if p in have]
        tries = [["CPUExecutionProvider"]]
        if device == "Auto" and gpu:
            tries.insert(0, gpu + ["CPUExecutionProvider"])
        error = None
        for providers in tries:         # a graphics card that fails falls back to the CPU
            options = ort.SessionOptions()
            options.log_severity_level = 3
            if "DmlExecutionProvider" in providers:
                options.enable_mem_pattern = False      # DirectML requires this
            try:
                return ort.InferenceSession(path, options, providers=providers)
            except Exception as err:    # onnxruntime raises many unrelated types
                error = err
        raise DetectorError("The model could not be loaded: %s" % str(error)[:200])

    def _names(self, path):
        """Class names from the model, or from a .txt beside it with one per line."""
        text = self.session.get_modelmeta().custom_metadata_map.get("names", "")
        try:
            names = ast.literal_eval(text)
            names = [names[k] for k in sorted(names)] if isinstance(names, dict) else list(names)
            return [str(n) for n in names]
        except (ValueError, SyntaxError, TypeError):
            pass
        try:
            with open(os.path.splitext(path)[0] + ".txt", encoding="utf-8") as fh:
                return [line.strip() for line in fh if line.strip()]
        except (OSError, ValueError):
            return []

    def find(self, frame, confidence, overlap):
        np = self.np
        fw, fh = min(frame.w, self.in_w), min(frame.h, self.in_h)
        left, top = (self.in_w - fw) // 2, (self.in_h - fh) // 2
        pixels = np.frombuffer(frame.data, np.uint8).reshape(frame.h, frame.w, 4)
        # The picture keeps its shape; the rest is the grey YOLO is trained with.
        page = np.full((self.in_h, self.in_w, 3), 114, np.uint8)
        page[top:top + fh, left:left + fw] = pixels[:fh, :fw, 2::-1]
        batch = (page.transpose(2, 0, 1)[None] / 255).astype(
            np.float16 if self.half else np.float32)
        out = self.session.run(None, {self.input: batch})[0]
        boxes = decode(np, out, len(self.labels), confidence, overlap)
        return [Detection(self.labels[c] if c < len(self.labels) else "Class %d" % c, s,
                          (x - left) / frame.w, (y - top) / frame.h, w / frame.w, h / frame.h)
                for x, y, w, h, s, c in boxes]


def decode(np, out, classes, confidence, overlap):
    """Raw YOLO output to [(x, y, w, h, score, class)] in model pixels, best first."""
    a = np.asarray(out, np.float32)
    a = a[0] if a.ndim == 3 else a
    if a.ndim != 2 or min(a.shape) < 5:
        raise DetectorError("This model's output is not a YOLO detection layout.")
    if a.shape[1] == 6 and a.shape[0] <= 1000 and classes != 1 or (
            a.shape[1] == 6 and a.shape[0] <= 300):
        # v10 and later: finished boxes as left, top, right, bottom, score, class
        a = a[a[:, 4] >= confidence]
        return [((r[0] + r[2]) / 2, (r[1] + r[3]) / 2, r[2] - r[0], r[3] - r[1], r[4], int(r[5]))
                for r in a.tolist()]
    if a.shape[0] < a.shape[1]:
        a = a.T                         # v8 and v11: one column per box
        scores = a[:, 4:]
    elif classes and a.shape[1] == 4 + classes:
        scores = a[:, 4:]
    else:
        scores = a[:, 4:5] * a[:, 5:]   # v5: how sure it is a thing, times which thing
    kind = scores.argmax(1)
    best = scores[np.arange(len(a)), kind]
    keep = best >= confidence
    a, kind, best = a[keep, :4], kind[keep], best[keep]
    order = np.argsort(-best)[:300]
    a, kind, best = a[order], kind[order], best[order]
    lo, hi, area = a[:, :2] - a[:, 2:] / 2, a[:, :2] + a[:, 2:] / 2, a[:, 2] * a[:, 3]
    out, left = [], np.arange(len(a))
    while len(left):                    # drop weaker boxes that cover the same thing
        i, left = left[0], left[1:]
        out.append((*a[i].tolist(), float(best[i]), int(kind[i])))
        side = np.clip(np.minimum(hi[i], hi[left]) - np.maximum(lo[i], lo[left]), 0, None)
        both = side[:, 0] * side[:, 1]
        same = (both / (area[i] + area[left] - both + 1e-9) > overlap) & (kind[left] == kind[i])
        left = left[~same]
    return out
