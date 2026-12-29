# Industrial gauge inspection on a quadruped robot

[**Watch the 22-second gauge demo**](https://youtu.be/6RnczEzJYv0) · [Try the interactive example](https://donald-lin.github.io/gauge-reader.html) · [Read the decision logic](gauge.py)

A thermometer was below 50 °C. My early reader reported **227 °C**. The camera saw a tiny dial, and the short, thick counterweight and nearby red markings produced a stronger response than the needle tip.

In my graduate research, I separated two questions. Where is the needle axis? Which end of that axis points to the scale? When the image cannot support an answer, the reader withholds the measurement.

![A calibrated ring distinguishes the needle tip from its counterweight. Seven synthetic readings illustrate how four consistent samples determine the median.](trace.svg)

## From camera to measurement

1. **Find the gauge.** YOLO proposes candidates. CLIP and a reference image help verify the target. The pan-tilt-zoom camera centers and enlarges the dial.
2. **Register the scale.** SIFT matches and RANSAC map calibration points into the live image so the center and scale move with the gauge.
3. **Resolve the direction.** After finding the axis near the hub, compare the two ends in a narrow ring that only the tip should reach. On the test thermometer this was roughly 68–80% of the radius. Require a minimum response of 0.05 and a 1.4× advantage.
4. **Check image quality.** The standard path requires a dial at least 350 pixels wide, sharpness of at least 60 and angular prominence of at least 0.08. A separate small-dial method handles some distant views.
5. **Confirm the reading.** Of the last seven numeric readings, find the largest group within a tolerance around one candidate. Require at least four members and report their median. The tolerance is 3% of the scale span, or 6% for small dials, with a floor of one scale unit.

## Reproduce two decisions

With Python 3.10+ and no dependencies, run

```sh
python3 gauge.py
python3 -m unittest -v
```

[The example](gauge.py) starts with synthetic features after registration. Switch the two ring scores to see the wrong end give 300 °C instead of 120 °C. Then try two nearly equal scores. The reader declines to choose a tip.

The second example feeds the voter four consistent values followed by three outliers. The displayed result stays at 120 °C. [Tests](test_gauge.py) cover scale wraparound, counterclockwise dials, threshold boundaries, ambiguous tips, window expiry and tied groups.

This focused implementation omits image acquisition, inference, pixel-level registration, temporal angle fusion and the small-dial image estimator. It withholds out-of-arc values while the research system can also flag a reading as below or above range.

## What the physical tests showed

These results come from Chapter 7 of my thesis. The reference readings were visual estimates. Each row describes a separate test.

| Setting | Observation | Limit |
| --- | --- | --- |
| Lab thermometer, five zoom settings, 50 trials | Withheld all 20 readings at the two smallest sizes. Correctly reported below range in the other 30. | Tests the size check at one needle position. |
| Lab thermometer near 120 °C, 20 trials | Maximum difference of 1.9 °C, about 0.8% of full scale. | One region of the scale, using a visual reference. |
| Plant pressure gauge, one trial | Correctly flagged low pressure. The numerical reading differed by 3.5% of full scale. | Manual focus. One field observation cannot establish general accuracy. |

The next evaluation would use calibrated references, more gauge styles and a broader range of needle positions.

[Related research on fall detection](https://github.com/donald-lin/edge-ai-rescue-robot) · [Watch the 12-second robot demo](https://www.youtube.com/watch?v=PV0XC2tC0Ik)
