"""Reads text in a picture with the text reader built into Windows.

Nothing is installed or sent anywhere. Windows PowerShell stays open in the
background and answers one picture at a time.
"""
import base64
import json
import queue
import re
import subprocess
import threading
from collections import Counter, namedtuple

from .win import Frame

Line = namedtuple("Line", "text x y w h")       # in pixels of the picture
FIRST, NEXT = 40, 15        # seconds to wait: starting takes longer
PAD = 14                    # pixels of plain space around a scrap
MOST = 12                   # scraps read for one picture
# How a scrap is shown to the reader, as (enlarged, gap between copies). It is picky:
# in tests on drawn text no single size read more than two thirds, but together they do.
TRIES = ((1, 0.4), (2, 0.25), (3, 0.4), (3, 1.0), (2, 0.4), (4, 0.4))
SHORT = re.compile(r"\d{1,3}(?:\.\d+)?\s?%|[\d][\d,.]*[kmbt]?\s?/\s?\d[\d,.]*[kmbt]?"
                   r"|\bcompleted?\b!?|[x\u00d7]\s?\d[\d,.]*[kmb]?", re.I)

_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
function Send-Line($value) {
  $json = ConvertTo-Json -InputObject $value -Compress -Depth 4
  [Console]::Out.WriteLine([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($json)))
  [Console]::Out.Flush()
}
try {
  Add-Type -AssemblyName System.Runtime.WindowsRuntime
  $null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
  $null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType = WindowsRuntime]
  $null = [Windows.Graphics.Imaging.BitmapTransform, Windows.Foundation, ContentType = WindowsRuntime]
  $null = [Windows.Globalization.Language, Windows.Foundation, ContentType = WindowsRuntime]
  $asTask = [WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
  function Wait-Result($operation, $type) {
    $asTask.MakeGenericMethod($type).Invoke($null, @($operation)).GetAwaiter().GetResult()
  }
  $engine = $null
  foreach ($language in [Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages) {
    if (-not $engine -and $language.LanguageTag -like 'en*') {
      $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($language)
    }
  }
  if (-not $engine) { throw 'Windows has no English text reader. Add English in Windows language settings.' }
} catch { Send-Line @{ error = $_.Exception.Message }; exit 1 }
while ($null -ne ($text = [Console]::In.ReadLine())) {
  try {
    $memory = New-Object IO.MemoryStream (, [Convert]::FromBase64String($text.Substring(2)))
    $stream = [IO.WindowsRuntimeStreamExtensions]::AsRandomAccessStream($memory)
    $decoder = Wait-Result ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $resize = New-Object Windows.Graphics.Imaging.BitmapTransform
    $resize.ScaledWidth = $decoder.PixelWidth * [int]$text.Substring(0, 1)
    $resize.ScaledHeight = $decoder.PixelHeight * [int]$text.Substring(0, 1)
    $resize.InterpolationMode = 'Linear'
    $picture = Wait-Result ($decoder.GetSoftwareBitmapAsync([Windows.Graphics.Imaging.BitmapPixelFormat]::Bgra8, [Windows.Graphics.Imaging.BitmapAlphaMode]::Ignore, $resize, [Windows.Graphics.Imaging.ExifOrientationMode]::IgnoreExifOrientation, [Windows.Graphics.Imaging.ColorManagementMode]::DoNotColorManage)) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $found = Wait-Result ($engine.RecognizeAsync($picture)) ([Windows.Media.Ocr.OcrResult])
    $lines = @(foreach ($line in $found.Lines) {
      $boxes = @($line.Words | ForEach-Object { $_.BoundingRect })
      $left = ($boxes | ForEach-Object { $_.X } | Measure-Object -Minimum).Minimum
      $top = ($boxes | ForEach-Object { $_.Y } | Measure-Object -Minimum).Minimum
      $right = ($boxes | ForEach-Object { $_.X + $_.Width } | Measure-Object -Maximum).Maximum
      $bottom = ($boxes | ForEach-Object { $_.Y + $_.Height } | Measure-Object -Maximum).Maximum
      @{ t = $line.Text; b = @($left, $top, ($right - $left), ($bottom - $top)) }
    })
    $picture.Dispose(); $stream.Dispose(); $memory.Dispose()
    Send-Line @{ lines = $lines }
  } catch { Send-Line @{ error = $_.Exception.Message } }
}
"""


def _scraps(frame, lines):
    """The parts of a picture where no text was found, as (x, y, w, h)."""
    out, bands = [], []
    for n in lines:
        if bands and n.y < bands[-1][1]:
            bands[-1][1] = max(bands[-1][1], n.y + n.h)
            bands[-1][2].append(n)
        else:
            bands.append([n.y, n.y + n.h, [n]])
    edge = 0
    for top, bottom, _ in bands + [[frame.h, frame.h, []]]:
        if top - edge >= 14:
            out.append((0, int(edge), frame.w, int(top - edge)))
        edge = bottom
    for top, bottom, row in bands:
        y, h = max(0, int(top) - 5), int(bottom - top) + 10
        left, right = int(min(n.x for n in row)) - 4, int(max(n.x + n.w for n in row)) + 4
        out += [(x, y, w, min(h, frame.h - y)) for x, w in ((0, left), (right, frame.w - right))
                if w >= 24]
    return out


def _runs(marks, gap):
    """Join sorted positions into (first, last) runs, bridging small gaps."""
    out = []
    for m in marks:
        if out and m - out[-1][1] <= gap:
            out[-1][1] = m
        else:
            out.append([m, m])
    return out


def _text_boxes(frame, scrap):
    """Clusters inside a scrap that are shaped like a short text, as (x, y, w, h)."""
    x, y, w, h = scrap
    px, edges, every = memoryview(frame.data).cast("I"), {}, {}
    for row in range(y, y + h):
        at = row * frame.w + x
        line = px[at:at + w].tolist()
        # Text changes colour sharply every few pixels. Plain panels do not.
        found = [i for i, (m, n) in enumerate(zip(line, line[2:])) if m != n
                 and abs((m & 255) - (n & 255)) + abs((m >> 8 & 255) - (n >> 8 & 255))
                 + abs((m >> 16 & 255) - (n >> 16 & 255)) > 180]
        every[row] = set(found)
        if len(found) >= 3:
            edges[row] = found
    out = []
    for top, bottom in _runs(sorted(edges), 2):
        if not 10 <= bottom - top <= 80:
            continue
        # A border goes on above and below the text. Letters do not.
        border = every.get(top - 4, set()) & every.get(bottom + 4, set())
        border = {c + i for c in border for i in (-1, 0, 1)}
        columns = sorted({c for row in range(top, bottom + 1)
                          for c in edges.get(row, ())} - border)
        for left, right in _runs(columns, (bottom - top) * 0.5):
            tall, wide = bottom - top, right - left
            if wide >= 0.6 * tall and wide <= 14 * tall \
                    and sum(left <= c <= right for c in columns) >= 6:
                x0, x1 = max(0, x + left - 2), min(frame.w, x + right + 5)
                y0, y1 = max(0, top - 1), min(frame.h, bottom + 2)
                out.append((x0, y0, x1 - x0, y1 - y0))
    return out


def _percents(text):
    """Windows often reads % as 0/0. A goal of nothing cannot exist, so undo that."""
    return re.sub(r"(?<!\d)(\d{1,3}?) ?[0Oo\u00b0]/[0Oo\u00b0]?(?!\d)", r"\1%", text)


def _repeated(frame, box, space):
    """One scrap side by side, as light or dark text turned into black on white."""
    x, y, w, h = box
    rows = [memoryview(frame.data)[((y + i) * frame.w + x) * 4:((y + i) * frame.w + x + w) * 4]
            for i in range(h)]
    b, g, r = Counter(memoryview(b"".join(rows)).cast("I")).most_common(1)[0][0].to_bytes(4, "little")[:3]
    bright = 2 * (b + g + r) < 3 * 255 * 1.4       # light text unless the background is pale
    gap = max(4, int(h * space))
    out, wide, gap = [], max(300, 3 * (w + gap)), b"\xff" * (4 * gap)
    for row in rows:
        line = bytearray()
        for bb, gg, rr in zip(row[0::4], row[1::4], row[2::4]):
            off = (bb - b + gg - g + rr - r) if bright else (b - bb + g - gg + r - rr)
            v = 255 - min(255, max(0, off * 255 // max(1, (765 - b - g - r) if bright else b + g + r)))
            line += bytes((v, v, v, 255))
        out.append(((gap + bytes(line)) * (wide // w + 1))[:wide * 4])
    plain = [b"\xff" * (wide * 4)] * PAD
    return Frame(wide, h + 2 * PAD, b"".join(plain + out + plain))


class NoReader(Exception):
    """Text cannot be read on this computer. The message is shown to the user."""


class Reader:
    def __init__(self):
        self.lock, self.process, self.answers = threading.Lock(), None, None

    def _start(self):
        try:
            self.process = subprocess.Popen(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _SCRIPT],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                creationflags=0x08000000)       # no console window
        except OSError as err:
            raise NoReader("Windows PowerShell could not be started: %s" % err)
        self.answers = queue.Queue()

        def listen(pipe, answers):
            for raw in pipe:
                answers.put(raw)
            answers.put(None)
        threading.Thread(target=listen, args=(self.process.stdout, self.answers),
                         daemon=True).start()

    def read(self, frame, grow=1):
        """Every line of text in a picture, top to bottom. grow enlarges it first."""
        with self.lock:
            fresh = not self.process or self.process.poll() is not None
            if fresh:
                self._start()
            try:
                self.process.stdin.write(b"%d " % grow + base64.b64encode(frame.bmp()) + b"\n")
                self.process.stdin.flush()
            except OSError:
                pass                    # it closed: its last answer says why
            try:
                raw = self.answers.get(timeout=FIRST if fresh else NEXT)
                got = json.loads(base64.b64decode(raw)) if raw else {}
            except (queue.Empty, ValueError):
                got = {}
            if "lines" not in got:
                self._end()
                raise NoReader(got.get("error") or "Windows' text reader did not answer.")
        lines = [Line(row["t"], *(float(v) / grow for v in row["b"])) for row in got["lines"] or []]
        return sorted(lines, key=lambda n: (n.y, n.x))

    def read_all(self, frame):
        """As read(), then again where nothing was found.

        Windows skips a short text that stands alone, such as 45%. Repeating the scrap
        side by side makes a line long enough to be read. Only progress and counts are
        taken from this second look.
        """
        lines, odd = [], []
        for n in self.read(frame):
            text = re.sub(r"^[|1Il] (?=\d)", "", _percents(n.text))     # the bar's own edge
            # A few letters and digits run together are a number that was misread.
            bad = len(text) <= 7 and re.search(r"\d|^\W", text) and not SHORT.search(text)
            (odd if bad else lines).append(n._replace(text=text))
        boxes = list(dict.fromkeys(b for s in _scraps(frame, lines) for b in _text_boxes(frame, s)))
        for box in boxes[:MOST]:
            seen = Counter()                # votes from every size tried so far
            for grow, space in TRIES:
                got = self.read(_repeated(frame, box, space), grow)
                seen.update(m.group(0).replace(" ", "") for line in got
                            for m in SHORT.finditer(_percents(line.text)))
                text, times = seen.most_common(1)[0] if seen else ("", 0)
                if times >= 2 and times > 0.6 * sum(seen.values()):
                    lines.append(Line(text, float(box[0]), box[1] + max(0.0, got[0].y - PAD) if got else box[1],
                                      float(box[2]), min(got[0].h, box[3]) if got else box[3]))
                    break
        lines += [o for o in odd if not any(abs(o.y - n.y) < o.h and abs(o.x - n.x) < 2 * o.h
                                             for n in lines)]
        return sorted(lines, key=lambda n: (n.y, n.x))

    def _end(self):
        process, self.process = self.process, None
        if process:
            process.kill()
            process.wait(5)
            for pipe in (process.stdin, process.stdout):
                try:
                    pipe.close()
                except OSError:
                    pass

    def close(self):
        with self.lock:
            self._end()
