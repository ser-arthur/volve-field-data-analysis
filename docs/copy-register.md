# Copy register

All text on the dashboard lives in `dashboard/text.py`. This file sets the standard that text follows and lists every factual sentence with the evidence and the test that holds it.

## Standard

1. Say what is plotted before what it means. Each section has a grey caption above the chart saying what is plotted, and a "What it shows" paragraph below it with the findings.
2. Give the number, with its unit and the period it describes.
3. Mark interpretation as interpretation: "consistent with", "points to", "usually means". A sentence that reads the data without that marking has to be a measurement.
4. Fixed text stays true whatever the date range and resolution. Fixed text that quotes a number names the period it describes. Sentences that depend on the selection are built by the functions in `dashboard/text.py`.
5. Plain technical British English. No em dashes, no emoji, and no contrastive framing ("rather than", "not X but Y"): say what is. `tests/test_text.py` checks every fixed and computed string for these.
6. Every number in the text is checked by a test listed below. A number that can't be tested doesn't go in.

The page shows the file as reported. Where a value is known to be wrong (F-12's water on 24 and 25 May 2008), the page says so next to the chart and leaves the value in.

## Register

P1 is the Field Overview page, P2 the Well Diagnostics page. Tests are in `tests/`, named by file.

| ID | Sentence (short) | Evidence | Test |
|---|---|---|---|
| P1-1 | Record runs February 2008 to September 2016 | First and last day with hours on stream: 12 Feb 2008, 17 Sep 2016 | field: `test_record_span` |
| P1-2 | Five wells produced, one injected, F-5 did both, switching in April 2016 | Lives by role | wells: `test_producers_and_injectors_by_role`, `test_each_life_runs_from_first_to_last_day_with_volume_in_the_role` |
| P1-3 | Oil peaked at 8,924 Sm³/d in December 2008, from F-12 and F-14 alone | 276,639 Sm³ over 31 days; producers that month | field: `test_peak_month_volume_is_shown_as_a_daily_rate`, `test_only_f12_and_f14_produced_in_the_peak_month` |
| P1-4 | Water cut reached 5% on F-14 in June 2009 and F-12 in October 2009 | Water arrival rule | field: `test_water_arrival_month_per_producer` |
| P1-5 | Field water cut passed 50% in June 2010 and stayed above it | Crossing month | field: `test_field_water_cut_passes_50_percent_in_june_2010_and_stays_above` |
| P1-6 | Field oil 558, 743 and 862 thousand Sm³ in 2013, 2014 and 2015; newer wells came on, F-12 recovered, F-14 declined | Oil by year and well | field: `test_field_oil_by_year_2013_to_2015` |
| P1-7 | 30.3 million Sm³ injected, 25.4 million produced, cumulative VRR 1.20 | Life totals | field: `test_life_totals`, `test_cumulative_surface_vrr_over_the_field_life_is_1_196` |
| P1-8 | More withdrawn than injected in eight months, listed | Monthly VRR | field: `test_eight_months_withdrew_more_than_was_injected` |
| P1-9 | Injection started on 23 April 2008 | F-4's first day with injection | wells: `test_each_life_runs_from_first_to_last_day_with_volume_in_the_role`; field: `test_2008_efficiency_without_oil_before_injection` |
| P1-10 | F-14 shut-in pressure 256–271 bar in 2008 and 2009, 291–303 bar from August 2010 | Shut-in readings | pressure: `test_f14_shut_in_pressure_before_and_after_2010` |
| P1-11 | Above a Bo of 1.496, the life-of-field VRR in reservoir volumes falls below 1 | (injected − water) / oil over the life | field: `test_bo_at_which_life_vrr_is_one` |
| P1-12 | Water cut 80.2% in August 2016 | Monthly water cut | field: `test_august_2016_water_cut_and_surface_vrr` |
| P1-13 | Field GOR between 137 and 169 Sm³/Sm³ | Monthly GOR, 136.6 (June 2009) to 169.4 (September 2016) | field: `test_field_gor_range` |
| P1-14 | Same GOR to within 0.01% on five wells with water cuts from 7% to 94%, 15 June 2015 | That day's rows; the regime rule | field: `test_one_gas_oil_ratio_on_wells_with_very_different_water_cuts`, `test_gas_allocation_regimes` |
| P1-15 | May 2008 water cut of 11.5% comes from two days on F-12 with 8,020 Sm³ each | Monthly water cut; the rest of the month; event evidence | field: `test_may_2008_field_water_cut_comes_from_two_days_on_f12`; events: `test_f12_may_2008_water_is_ruled_out_by_its_instruments` |
| P1-16 | Oil per unit injected 0.73 in 2008, 0.37 in 2010, 0.15 to 0.27 in 2012–2016 | Oil and injection by year | field: `test_oil_gained_per_unit_of_water_injected_falls_after_2008` |
| P1-17 | 0.19 million Sm³ produced before injection; 0.65 without it | 2008 oil before 23 April | field: `test_2008_efficiency_without_oil_before_injection` |
| P1-18 | Months with under 120 hours on stream left out | `field.MIN_HOURS_FOR_RATE` | field: `test_well_rate_against_cumulative_uses_hours_on_stream` |
| P1-19 | Rate follows oil fraction: F-12 0.99 (January 2009 to November 2014), F-14 0.95 | Monthly rate while flowing, months with 120 hours or more | field: `test_oil_rate_follows_oil_fraction` |
| P1-20 | "Points to water cut setting the oil rate" | Interpretation, marked | none |
| P1-21 | "Consistent with the reservoir producing above its bubble point" | Interpretation, marked; the file has no bubble point | none |
| P2-1 | F-5 injected until April 2016, then produced | Lives | wells: `test_each_life_runs_from_first_to_last_day_with_volume_in_the_role` |
| P2-2 | F-12, 24–25 May 2008: 8,020 Sm³ a day against under 30 on the three days either side, choke and wellhead pressure unchanged | Days around the event | events: `test_f12_may_2008_water_is_ruled_out_by_its_instruments` |
| P2-3 | F-12 shut in 30 November to 31 December 2014; water cut 96.2%, 31.1%, then 77.5% by December 2015 | F-12 daily and monthly water cut | events: `test_f12_shut_in_and_change_in_december_2014`; wells: `test_f12_water_cut_either_side_of_its_december_2014_shut_in` |
| P2-4 | Build-up sentence for each well, computed | Build-up speed by well | pressure: `test_build_up_speed_separates_the_wells`; text: `test_build_up_sentence_says_when_a_well_levels_off_within_a_day` |
| P2-5 | F-12's gauge failed on 12 October 2010 | Gauge states | states: `test_f12_gauge_failed_on_12_october_2010_and_never_recovered`; well_figures: `test_f12_pressure_shows_the_failed_gauge` |
| P2-6 | Start month of each producer | Lives | wells: `test_producers_start_dates` |
| P2-7 | F-12 flowed at 4,582 Sm³/d in 2009, 202 in 2014, 568 in 2015 | Rate while flowing by year | wells: `test_rate_while_flowing_by_year` |
| P2-8 | Readings more than 5 °C colder left out; kills on F-15 D and F-14 in July 2016 | `pressure.COLD_MARGIN`; kill readings | pressure: `test_cold_readings_from_well_kills_are_left_out`, `test_f14_final_build_up_before_the_kill_is_kept` |
| P2-9 | F-14 shut-in ranges | As P1-10 | As P1-10 |
| P2-10 | F-11 read 316 and 318 bar on 1 and 2 August 2013 | Shut-in readings | pressure: `test_f14_and_f11_on_the_same_shut_in_days` |
| P2-11 | Median rise 0.34 and 0.37 bar on the second day for F-12 and F-14; F-11 6.3 then 2.3 | Build-up speed by well | pressure: `test_build_up_speed_separates_the_wells` |
| P2-12 | F-15 D from 243 to 306 bar over 36 days from November 2014 | Build-up period | pressure: `test_f15d_still_building_after_36_days_from_november_2014` |
| P2-13 | "Fast build-up usually means fluid reaches the well easily" | Interpretation, marked | none |
| P2-14 | F-11 17.8 and 19.4 bar above F-14 on 1 and 2 August 2013; within 7 bar on the four shared days in 2014 and 2015 | Same-day pairs | pressure: `test_f14_and_f11_on_the_same_shut_in_days` |
| P2-15 | Comparisons with F-1 C or F-15 D "mostly reflect how far their slow build-ups had got" | Interpretation, marked | none |

The README's findings quote P1-7, P1-10, P1-11, P1-14, P1-19, P2-2 and P2-5, and `tests/test_text.py` holds the README to the same standard as the page.

The notebook, `volve-walkthrough.ipynb`, quotes P1-14 and P2-2 and prints its other figures from the package. `tests/test_notebook.py` reruns its code against the package, checks that its saved output is current, and holds its text to the same standard.

Every value above was also recomputed from the raw spreadsheet by a separate route, outside the `volve` package, before it went into the text.
