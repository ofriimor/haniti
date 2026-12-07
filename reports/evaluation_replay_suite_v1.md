# Evaluation report — replay_suite_v1

> **SYNTHETIC DATA — exercises logic only. Not evidence of real-world accuracy.**

Scenarios: 144 · ground-truth parking events: 156 · suppressed low-confidence candidates: 12

| Metric | Segment | Numerator | Denominator | Value | 95% CI | Definition |
|---|---|---|---|---|---|---|
| parking_detection_precision | all | 156 | 156 | 1.0 | 0.976–1.0 | detected parking events that were real / all detected parking events |
| parking_detection_recall | all | 156 | 156 | 1.0 | 0.976–1.0 | real parking events detected / all real parking events |
| false_positive_rate | all | 0 | 180 | 0.0 | 0.0–0.0209 | non-parking stops reported as parking / all non-parking stops |
| false_negative_rate | all | 0 | 156 | 0.0 | 0.0–0.024 | real parking events missed / all real parking events |
| parking_detection_precision | environment=open_air | 84 | 84 | 1.0 | 0.9563–1.0 | detected parking events that were real / all detected parking events |
| parking_detection_recall | environment=open_air | 84 | 84 | 1.0 | 0.9563–1.0 | real parking events detected / all real parking events |
| false_positive_rate | environment=open_air | 0 | 180 | 0.0 | 0.0–0.0209 | non-parking stops reported as parking / all non-parking stops |
| false_negative_rate | environment=open_air | 0 | 84 | 0.0 | 0.0–0.0437 | real parking events missed / all real parking events |
| parking_detection_precision | environment=underground | 72 | 72 | 1.0 | 0.9493–1.0 | detected parking events that were real / all detected parking events |
| parking_detection_recall | environment=underground | 72 | 72 | 1.0 | 0.9493–1.0 | real parking events detected / all real parking events |
| false_positive_rate | environment=underground | 0 | 0 | None | n/a | non-parking stops reported as parking / all non-parking stops |
| false_negative_rate | environment=underground | 0 | 72 | 0.0 | 0.0–0.0507 | real parking events missed / all real parking events |
| floor_accuracy_conditional | all | 48 | 60 | 0.8 | 0.6822–0.8817 | correct floor / sessions where a floor value was shown |
| floor_success_end_to_end | all | 48 | 72 | 0.6667 | 0.5518–0.7647 | correct floor / all sessions with ground-truth floor (missing counts as failure) |
| floor_coverage | all | 60 | 72 | 0.8333 | 0.7309–0.902 | sessions where a floor value was shown / all sessions with ground truth |
| floor_unsupported_claims | all | 0 | 60 | 0.0 | 0.0–0.0602 | wrong floor shown WITHOUT a disagreement warning / all floor values shown |
| floor_wrong_but_flagged | all | 12 | 60 | 0.2 | 0.1183–0.3178 | wrong floor shown WITH a 'sources disagree' warning / all floor values shown |
| zone_accuracy_conditional | all | 48 | 48 | 1.0 | 0.9259–1.0 | correct zone / sessions where a zone value was shown |
| zone_success_end_to_end | all | 48 | 72 | 0.6667 | 0.5518–0.7647 | correct zone / all sessions with ground-truth zone (missing counts as failure) |
| zone_coverage | all | 48 | 72 | 0.6667 | 0.5518–0.7647 | sessions where a zone value was shown / all sessions with ground truth |
| zone_unsupported_claims | all | 0 | 48 | 0.0 | 0.0–0.0741 | wrong zone shown WITHOUT a disagreement warning / all zone values shown |
| zone_wrong_but_flagged | all | 0 | 48 | 0.0 | 0.0–0.0741 | wrong zone shown WITH a 'sources disagree' warning / all zone values shown |
| spot_accuracy_conditional | all | 48 | 48 | 1.0 | 0.9259–1.0 | correct spot / sessions where a spot value was shown |
| spot_success_end_to_end | all | 48 | 72 | 0.6667 | 0.5518–0.7647 | correct spot / all sessions with ground-truth spot (missing counts as failure) |
| spot_coverage | all | 48 | 72 | 0.6667 | 0.5518–0.7647 | sessions where a spot value was shown / all sessions with ground truth |
| spot_unsupported_claims | all | 0 | 48 | 0.0 | 0.0–0.0741 | wrong spot shown WITHOUT a disagreement warning / all spot values shown |
| spot_wrong_but_flagged | all | 0 | 48 | 0.0 | 0.0–0.0741 | wrong spot shown WITH a 'sources disagree' warning / all spot values shown |
| floor_accuracy_conditional | kind=underground | 24 | 24 | 1.0 | 0.862–1.0 | correct floor / sessions where a floor value was shown |
| floor_success_end_to_end | kind=underground | 24 | 24 | 1.0 | 0.862–1.0 | correct floor / all sessions with ground-truth floor (missing counts as failure) |
| floor_coverage | kind=underground | 24 | 24 | 1.0 | 0.862–1.0 | sessions where a floor value was shown / all sessions with ground truth |
| floor_unsupported_claims | kind=underground | 0 | 24 | 0.0 | 0.0–0.138 | wrong floor shown WITHOUT a disagreement warning / all floor values shown |
| floor_wrong_but_flagged | kind=underground | 0 | 24 | 0.0 | 0.0–0.138 | wrong floor shown WITH a 'sources disagree' warning / all floor values shown |
| floor_accuracy_conditional | kind=underground_no_photo | 12 | 12 | 1.0 | 0.7575–1.0 | correct floor / sessions where a floor value was shown |
| floor_success_end_to_end | kind=underground_no_photo | 12 | 24 | 0.5 | 0.3143–0.6857 | correct floor / all sessions with ground-truth floor (missing counts as failure) |
| floor_coverage | kind=underground_no_photo | 12 | 24 | 0.5 | 0.3143–0.6857 | sessions where a floor value was shown / all sessions with ground truth |
| floor_unsupported_claims | kind=underground_no_photo | 0 | 12 | 0.0 | 0.0–0.2425 | wrong floor shown WITHOUT a disagreement warning / all floor values shown |
| floor_wrong_but_flagged | kind=underground_no_photo | 0 | 12 | 0.0 | 0.0–0.2425 | wrong floor shown WITH a 'sources disagree' warning / all floor values shown |
| floor_accuracy_conditional | kind=underground_wrong_sign | 0 | 12 | 0.0 | 0.0–0.2425 | correct floor / sessions where a floor value was shown |
| floor_success_end_to_end | kind=underground_wrong_sign | 0 | 12 | 0.0 | 0.0–0.2425 | correct floor / all sessions with ground-truth floor (missing counts as failure) |
| floor_coverage | kind=underground_wrong_sign | 12 | 12 | 1.0 | 0.7575–1.0 | sessions where a floor value was shown / all sessions with ground truth |
| floor_unsupported_claims | kind=underground_wrong_sign | 0 | 12 | 0.0 | 0.0–0.2425 | wrong floor shown WITHOUT a disagreement warning / all floor values shown |
| floor_wrong_but_flagged | kind=underground_wrong_sign | 12 | 12 | 1.0 | 0.7575–1.0 | wrong floor shown WITH a 'sources disagree' warning / all floor values shown |
| floor_accuracy_conditional | kind=underground_split | 12 | 12 | 1.0 | 0.7575–1.0 | correct floor / sessions where a floor value was shown |
| floor_success_end_to_end | kind=underground_split | 12 | 12 | 1.0 | 0.7575–1.0 | correct floor / all sessions with ground-truth floor (missing counts as failure) |
| floor_coverage | kind=underground_split | 12 | 12 | 1.0 | 0.7575–1.0 | sessions where a floor value was shown / all sessions with ground truth |
| floor_unsupported_claims | kind=underground_split | 0 | 12 | 0.0 | 0.0–0.2425 | wrong floor shown WITHOUT a disagreement warning / all floor values shown |
| floor_wrong_but_flagged | kind=underground_split | 0 | 12 | 0.0 | 0.0–0.2425 | wrong floor shown WITH a 'sources disagree' warning / all floor values shown |
| floor_barometer_only_accuracy_conditional | calibrated_profile | 48 | 48 | 1.0 | 0.9259–1.0 | correct floor_barometer_only / sessions where a floor_barometer_only value was shown |
| floor_barometer_only_success_end_to_end | calibrated_profile | 48 | 72 | 0.6667 | 0.5518–0.7647 | correct floor_barometer_only / all sessions with ground-truth floor_barometer_only (missing counts as failure) |
| floor_barometer_only_coverage | calibrated_profile | 48 | 72 | 0.6667 | 0.5518–0.7647 | sessions where a floor_barometer_only value was shown / all sessions with ground truth |
| floor_barometer_only_unsupported_claims | calibrated_profile | 0 | 48 | 0.0 | 0.0–0.0741 | wrong floor_barometer_only shown WITHOUT a disagreement warning / all floor_barometer_only values shown |
| floor_barometer_only_wrong_but_flagged | calibrated_profile | 0 | 48 | 0.0 | 0.0–0.0741 | wrong floor_barometer_only shown WITH a 'sources disagree' warning / all floor_barometer_only values shown |

| Distribution | n | median | p90 | median 95% CI (bootstrap) | unit |
|---|---|---|---|---|---|
| horizontal_error_all | 156 | 5.006 | 81.085 | 3.331–29.458 | m |
| horizontal_error_open_air | 84 | 2.069 | 4.287 | 1.592–2.768 | m |
| horizontal_error_underground | 72 | 64.916 | 85.326 | 50.676–74.713 | m |

Detection-score ECE: 0.2923 (n=156) · Floor-confidence ECE: 0.2173 (n=60)

Current-session checks passed: 24/24

Not measurable on this data: battery_consumption, time_to_locate_vehicle, number_of_user_interactions, route_completion_rate, provider_latency

## Failure cases (12)

- `underground-2700` — wrong_floor (shown {'label': '-4', 'level': -4}, truth -3)
- `underground-2701` — wrong_floor (shown {'label': '-4', 'level': -4}, truth -3)
- `underground-2702` — wrong_floor (shown {'label': '-4', 'level': -4}, truth -3)
- `underground-2703` — wrong_floor (shown {'label': '-4', 'level': -4}, truth -3)
- `underground-2704` — wrong_floor (shown {'label': '-4', 'level': -4}, truth -3)
- `underground-2705` — wrong_floor (shown {'label': '-4', 'level': -4}, truth -3)
- `underground-2706` — wrong_floor (shown {'label': '-4', 'level': -4}, truth -3)
- `underground-2707` — wrong_floor (shown {'label': '-4', 'level': -4}, truth -3)
- `underground-2708` — wrong_floor (shown {'label': '-4', 'level': -4}, truth -3)
- `underground-2709` — wrong_floor (shown {'label': '-4', 'level': -4}, truth -3)
- `underground-2710` — wrong_floor (shown {'label': '-4', 'level': -4}, truth -3)
- `underground-2711` — wrong_floor (shown {'label': '-4', 'level': -4}, truth -3)
