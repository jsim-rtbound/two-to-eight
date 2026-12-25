# Two to Eight

Track 3, Zero silent errors

## A. The statement to be tested

A vaccine refrigerator in India is kept between +2 °C and +8 °C, and a health worker writes down its temperature twice a day [1]. A month is sixty handwritten readings. In the national assessment of 2018, 55% of the vaccine stores visited had nobody who formally reviewed the logs [2].

Patram can copy the sixty readings in seconds. This work tests one statement about the copy: *a reading that the system accepts is the reading on the paper.* On 2756 values from ordinary pages the statement was false 2 times. On 1620 values from damaged pages it was false 13 times. Section D names every kind of failure.

## B. The method

Each page is read three times: once as fields in JSON, once as Markdown, and once more as fields from an enlarged picture. Each value is then given one of three states.

| State | Given when |
|---|---|
| Accept | the three readings agree, every token has a log-probability above -0.35, and no check on the page fails |
| Review | the readings differ, or a token is weak, or a check fails, or more than a tenth of the page is unsteady |
| Abstain | nothing legible was returned |

Two checks belong to these papers. (1) The log prints its own lowest and highest reading. If the sixty copied numbers do not give the same two, none of the sixty is accepted. (2) In the stock ledger, opening plus received minus given minus thrown must be the closing stock. A closed sum may stand in for a weak token. A log that is not settled is cut into halves and read again.

The limits were set on 22 practice pages and fixed before the test pages were read. They were not changed afterwards.

## C. The results

21 invented months, 102 pages, first run only. "Alone" is the same model asked once.

| Pages | Alone, wrong | Accepted | Wrong among accepted |
|---|---|---|---|
| Ordinary | 31 of 2756 | 2566 (93.1%) | 2 |
| Damaged, all | 204 of 1620 | 1037 (64.0%) | 13 |
| Crooked | 85 of 270 | 87 (32%) | 0 |
| Shadow | 4 of 270 | 269 (over 99%) | 3 |
| Stains | 0 of 270 | 270 (100%) | 0 |
| With an instruction to the reader | 3 of 270 | 268 (99%) | 2 |
| Out of focus | 68 of 270 | 26 (10%) | 2 |
| Faxed | 44 of 270 | 117 (43%) | 6 |

**One page explains the method.** In month K2 the JSON answer put the evening readings under "morning", and 27 of the 30 were wrong. Most of its tokens had a log-probability of almost zero, so the model was certain. The Markdown copy of the same page was right. The two did not agree, and not one of the 30 morning readings was accepted.

**Public benchmark.** On 60 tables of the FinTabNet test set [3], Patram alone answered 1179 of 1200 values with 19 wrong (98.4%). The system accepted 913 (76.1%), and none of these was wrong.

![The trade-off on damaged pages](tradeoff.svg)

The figure shows the damaged pages. The strictest settings are not the best ones here: reading the halves again (9) recovers 75 values and lets three more mistakes in than the settings without it.

## D. Where the statement is false

(1) **4.4 is read as 4.9.** Six of the 15 wrong values that passed are this pair, including both on ordinary pages. In our handwriting the two look alike, all three readings say 4.9, and the log-probability can be -0.005. A reading in the middle of the month has no companion: the printed lowest and highest do not touch it.

(2) **A fax blurs the digits.** Six readings passed with a wrong figure, four of them in the second reading of the halves. A seventh, 4.4 for 4.3, came through the halves of another page.

(3) **Two errors can cancel.** On one blurred ledger, 90 doses received and 90 given were both read as 40. The sum still closed, and the closed sum excused the weak tokens. A sum proves less than it seems when the same misreading can occur on both sides.

(4) **The decisions did not improve.** Fourteen written questions turn the values into IN USE, HOLD VACCINE or SEND BACK. Patram alone was already right on 21 of 21 months, and so is the system. Every wrong temperature that passed lies inside 2 to 8 °C, as the true one does. The gate protects the record; in this test it did not change a verdict.

(5) The forms are our own and the handwriting is a typeface. A worker who invents believable readings is not noticed. A person had to look at 190 of 2756 ordinary values, of which 161 had been read correctly.

## E. The next step

A daily mean, written by the worker or taken from a recorder, would give every reading a companion and expose failure (1). We would try it in one district, on one past month, with the recorder files beside the logs.

## Sources

[1] Ministry of Health and Family Welfare, Handbook for Vaccine and Cold Chain Handlers, India, 2016. [2] National Effective Vaccine Management Assessment, India, 2018. [3] Zheng et al., FinTabNet, 2021, CDLA-Permissive-1.0.
