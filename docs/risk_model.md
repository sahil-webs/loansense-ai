# Risk model report

**A demo for learning. It must not be used for real loans.** It never sees our applicants, and its
output is not part of any memo, rule or decision.

## Data

[Default of Credit Card Clients](https://doi.org/10.24432/C55S3H), I-Cheng Yeh, UCI Machine Learning
Repository, CC BY 4.0. 30,000 credit card customers of a bank in Taiwan in 2005, of whom 22.1% missed
the next payment. 35 repeated rows were removed.

## Ten findings (`python -m ml.explore`)

1. 22.1% defaulted, so always guessing "will pay" is 78% accurate and useless.
2. 13.8% of people who are not late now defaulted, against 69.1% of those two months late.
3. Risk does not keep rising after three months late, but those groups are very small.
4. The quarter with the lowest credit limits defaulted at 31.9%, the highest at 14.1%.
5. 24.2% of men and 20.8% of women defaulted.
6. People in their 30s defaulted least (20.3%), people in their 60s most (28.3%, only 314 people).
7. 345 people have education codes that the documentation does not explain.
8. 590 latest bills are negative (the bank owes the customer), and 2,115 are above the credit limit.
9. 966 people had no bills in six months, yet 35.9% of them defaulted. The data does not say why.
10. 35 rows repeat another row. Left in, a copy could land in both training and testing.

## Choices

Trained on 60% of people. Choices were made on another 20%. Results on those people:

| Model | Cost per person | ROC-AUC | PR-AUC |
| --- | --- | --- | --- |
| Flag nobody | 1.106 | | |
| Rule: flag anyone 2+ months late | 0.794 | | |
| Flag everybody | 0.779 | | |
| Logistic regression | 0.571 | 0.756 | 0.516 |
| **XGBoost** | 0.562 | 0.782 | 0.567 |
| XGBoost with sex, age, education, marriage | 0.553 | 0.782 | 0.568 |

- **XGBoost** ranks people better than logistic regression, though the cost is only slightly lower.
- **Personal details were left out.** They hardly changed the ranking, and nobody should pay more for them.
- **Cost** assumes that missing one defaulter is as bad as wrongly flagging five good payers. That "5"
  is made up. A real lender must choose it, and it changes the threshold.
- **Threshold:** flag at 15% or more, the lowest cost on these people.
- **Class imbalance** is handled by the threshold. Class weights would make the probabilities wrong.

## Final score

On the last 20% (5,993 people), scored once:

| Measure | Result |
| --- | --- |
| ROC-AUC | 0.783 (95% range 0.768 to 0.797) |
| PR-AUC | 0.560 (guessing gives 0.22) |
| Defaulters caught | 79% |
| Good payers wrongly flagged | 42% |
| Flagged people who really defaulted | 35% |
| Cost per person | 0.559 (flag nobody: 1.106, late rule: 0.765) |

The probabilities are close to reality: the tenth of people with the highest estimates had an average
estimate of 69%, and 71% of them defaulted.

## Groups

| Group | Defaulted | Good payers flagged | Defaulters caught |
| --- | --- | --- | --- |
| Women | 21% | 40% | 78% |
| Men | 24% | 44% | 80% |
| Age 21-29 | 23% | 48% | 80% |
| Age 30-39 | 20% | 37% | 79% |
| Age 40-49 | 23% | 40% | 77% |
| Age 50+ | 24% | 45% | 79% |

Good payers under 30 are flagged more often than those in their 30s, although the model never sees age.
Other features can carry the same information, so leaving a column out does not make a model fair.

## Why it does not fit a patpedhi

- Different country, year, product and people.
- It needs six months of credit card history, which our loan form does not collect.
- It only contains people who already had a card, not people who were refused one.
