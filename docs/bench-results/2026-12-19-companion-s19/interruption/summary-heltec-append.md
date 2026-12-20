| trial | reset ms | next before | next after | first before | first after | file switch seen | outcome | verdict | why |
|---|---|---|---|---|---|---|---|---|---|
| heltec-app-01 | 1563 | 8 | 53 | 0 | 0 | no | same journal | FAIL | events not consecutive from 8 to 52 |
| heltec-app-02 | 2309 | 53 | 8 | 0 | 0 | no | new journal ID (recovery), GAP expected | PASS |  |
| heltec-app-03 | 2243 | 8 | 78 | 0 | 0 | no | same journal | PASS |  |
| heltec-app-04 | 1450 | 78 | 129 | 0 | 0 | no | same journal | FAIL | events not consecutive from 78 to 128 |
| heltec-app-05 | 2366 | 16 | 90 | 0 | 0 | no | same journal | PASS |  |
| heltec-app-06 | 790 | 98 | 132 | 0 | 0 | no | same journal | PASS |  |
| heltec-app-07 | 874 | 140 | 173 | 0 | 0 | no | same journal | PASS |  |
| heltec-app-08 | 989 | 181 | 219 | 0 | 0 | no | same journal | PASS |  |
| heltec-app-09 | 1677 | 227 | 282 | 0 | 0 | no | same journal | PASS |  |
| heltec-app-10 | 2094 | 290 | 354 | 0 | 0 | no | same journal | PASS |  |
| heltec-app-11 | 790 | 362 | 395 | 0 | 0 | no | same journal | PASS |  |
| heltec-app-12 | 2021 | 403 | 468 | 0 | 0 | no | same journal | PASS |  |
| heltec-app-13 | 2194 | 476 | 499 | 0 | 0 | no | same journal | PASS |  |
| heltec-app-14 | 2444 | 507 | 531 | 0 | 0 | no | same journal | PASS |  |
| heltec-app-15 | 601 | 539 | 550 | 0 | 0 | no | same journal | PASS |  |
| heltec-app-16 | 1492 | 558 | 576 | 0 | 0 | no | same journal | PASS |  |
| heltec-app-17 | 2243 | 584 | 607 | 0 | 0 | no | same journal | PASS |  |
| heltec-app-18 | 911 | 615 | 629 | 0 | 0 | no | same journal | PASS |  |
| heltec-app-19 | 1736 | 637 | 695 | 0 | 0 | no | same journal | PASS |  |
| heltec-app-20 | 1276 | 703 | 748 | 0 | 0 | no | same journal | PASS |  |

20 trials, 18 PASS, 2 FAIL, 0 file switches seen, 1 recoveries to a new journal ID
