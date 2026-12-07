// Where CMD:PATTERN:MARKS draws its squares (util/CalibrationPattern.h).

#include <gtest/gtest.h>

#include <algorithm>
#include <utility>

#include "util/CalibrationPattern.h"

namespace {

constexpr int TL = 0, TR = 1, BR = 2, BL = 3, ORIENT = 4;

int distance2(const CalibrationPattern& p, const int a, const int b) {
  const int dx = p.x[a] - p.x[b];
  const int dy = p.y[a] - p.y[b];
  return dx * dx + dy * dy;
}

TEST(CalibrationPatternTest, SquaresSitInTheCornersOfTheViewableArea) {
  CalibrationPattern p;
  ASSERT_TRUE(p.layOut(480, 800, 10, 4, 20, 6));
  EXPECT_EQ(p.size, std::min(480 - 10, 800 - 30) / 12);
  const int inset = p.size * 3 / 10;
  EXPECT_EQ(p.x[TL], 6 + inset);
  EXPECT_EQ(p.y[TL], 10 + inset);
  EXPECT_EQ(p.x[TR] + p.size, 480 - 4 - inset);
  EXPECT_EQ(p.y[TR], p.y[TL]);
  EXPECT_EQ(p.x[BR], p.x[TR]);
  EXPECT_EQ(p.y[BR] + p.size, 800 - 20 - inset);
  EXPECT_EQ(p.x[BL], p.x[TL]);
  EXPECT_EQ(p.y[BL], p.y[BR]);
}

// A camera tells the first corner by the square beside it, so that square must be nearer to it than to anything else,
// and no two corners nearer each other than the pair.
TEST(CalibrationPatternTest, TheOrientationSquareMarksTheTopLeftWhateverTheShape) {
  for (const auto& [w, h] :
       {std::pair{800, 480}, std::pair{480, 800}, std::pair{240, 416}, std::pair{960, 540}, std::pair{96, 96}}) {
    CalibrationPattern p;
    ASSERT_TRUE(p.layOut(w, h, 0, 0, 0, 0)) << w << "x" << h;
    const int pair = distance2(p, TL, ORIENT);
    EXPECT_GT(p.x[ORIENT], p.x[TL] + p.size) << "apart from the first corner";
    for (int a = 0; a < CalibrationPattern::COUNT; ++a) {
      for (int b = a + 1; b < CalibrationPattern::COUNT; ++b) {
        if (a == TL && b == ORIENT) continue;
        EXPECT_GT(distance2(p, a, b), 4 * pair) << w << "x" << h << " squares " << a << "," << b;
      }
    }
    for (int i = 0; i < CalibrationPattern::COUNT; ++i) {
      EXPECT_GE(p.x[i], 0);
      EXPECT_GE(p.y[i], 0);
      EXPECT_LE(p.x[i] + p.size, w);
      EXPECT_LE(p.y[i] + p.size, h);
    }
  }
}

TEST(CalibrationPatternTest, ATinyViewableAreaIsRefused) {
  CalibrationPattern p;
  EXPECT_FALSE(p.layOut(95, 800, 0, 0, 0, 0));
  EXPECT_FALSE(p.layOut(800, 480, 200, 0, 200, 0));
  EXPECT_FALSE(p.layOut(0, 0, 0, 0, 0, 0));
}

}  // namespace
