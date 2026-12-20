| trial | reset ms | next before | next after | first before | first after | file switch seen | outcome | verdict | why |
|---|---|---|---|---|---|---|---|---|---|
| heltec-rot-01 | 1145 | 870 | 910 | 0 | 0 | no | same journal | PASS |  |
| heltec-rot-02 | 2072 | 918 | 983 | 0 | 0 | no | same journal | PASS |  |
| heltec-rot-03 | 1463 | 1504 | 1552 | 624 | 624 | no | same journal | PASS |  |
| heltec-rot-04 | 1677 | 1552 | 1560 | 624 | 624 | no | same journal | PASS |  |
| heltec-rot-05 | 685 | 1578 | 1568 | 624 | 624 | no | same journal | FAIL | next sequence went backwards; GAP reported for a cursor the journal still holds; events not consecutive from 1578 to 1567 |
| heltec-rot-06 | 1147 | - | - | - | - | no | - | FAIL | radio did not answer after the pre-trial reset |
| heltec-rot-07 | 2191 | - | - | - | - | no | - | FAIL | radio did not answer before the trial |
| heltec-rot-08 | 1117 | - | - | - | - | no | - | FAIL | radio did not answer before the trial |
| heltec-rot-09 | 2131 | - | - | - | - | no | - | FAIL | radio did not answer before the trial |

9 trials, 4 PASS, 5 FAIL, 0 file switches seen, 0 recoveries to a new journal ID
