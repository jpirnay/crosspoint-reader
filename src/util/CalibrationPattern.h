#pragma once

#include <algorithm>
#include <iterator>

// Where CMD:PATTERN:MARKS (SerialTestApi.cpp) draws its squares: one in each corner of the viewable
// area and one more beside the top left one, so a camera that sees them can tell the screen's top
// left from its other corners whichever way the reader is turned or mirrored in its picture. All in
// the screen's coordinates as it is shown, which the renderer turns into the panel's. Kept free of
// the device so it can be tested on the host.
struct CalibrationPattern {
  // Top left, top right, bottom right, bottom left, then the orientation square right of the first.
  static constexpr int COUNT = 5;
  int size = 0;
  int x[COUNT] = {};
  int y[COUNT] = {};

  // `width` x `height` is the screen; the margins are the parts of it the bezel may cover. False
  // when the viewable area is too small for the squares to stay apart.
  bool layOut(const int width, const int height, const int top, const int right, const int bottom, const int left) {
    const int viewW = width - left - right;
    const int viewH = height - top - bottom;
    size = std::min(viewW, viewH) / 12;
    // The squares are a few camera pixels across at the least; a gap of 2/5 of a square keeps the
    // orientation square nearer the first corner than any corner is to another.
    if (size < 8) return false;
    const int inset = size * 3 / 10;
    const int gap = size * 2 / 5;
    const int x0 = left + inset;
    const int y0 = top + inset;
    const int x1 = width - right - inset - size;
    const int y1 = height - bottom - inset - size;
    const int xs[COUNT] = {x0, x1, x1, x0, x0 + size + gap};
    const int ys[COUNT] = {y0, y0, y1, y1, y0};
    std::copy(std::begin(xs), std::end(xs), x);
    std::copy(std::begin(ys), std::end(ys), y);
    return true;
  }
};
