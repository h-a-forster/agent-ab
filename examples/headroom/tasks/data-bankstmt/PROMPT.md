Implement `parse_statement(text)` in `bankstmt.py`. It reads the text export of a bank statement
(columns aligned with spaces, as produced by a PDF-to-text tool) and checks its running balance.
Keep `Transaction` and `Statement` as they are. Standard library only; money is
`decimal.Decimal`.

Example input:

```
ACME BANK                             Account 12-3456-7890123-00
Period: 28 Dec 2023 to 27 Jan 2024
Date    Description                        Debit      Credit      Balance
Opening balance                                                  1,234.56
29 Dec  CARD 1234 COUNTDOWN                45.60                 1,188.96
        AUCKLAND NZ
02 Jan  SALARY ACME LTD                               2,500.00
02 Jan  RENT                            1,000.00                 2,688.96
Page 1 of 2
Date    Description                    Debit      Credit      Balance
05 Jan  REFUND                                    10.00          2,698.96
Closing balance                                                  2,698.96
```

## Lines

`text` is split with `str.splitlines()`; lines are numbered from 1. Each line is first expanded
with `str.expandtabs(8)`; all column positions below are 0-based positions in the expanded line.
Each line is classified by the first rule that matches:

1. empty or whitespace-only: ignored;
2. a page footer, `Page <digits> of <digits>` with optional surrounding whitespace: ignored;
3. a **period line**: after stripping, `Period: DD Mon YYYY to DD Mon YYYY` (single spaces, `DD`
   two digits, `Mon` as `Jan` ... `Dec`, real dates, start <= end, and end earlier than the same
   day and month one year after start; a 29 Feb start counts as 1 Mar); otherwise it is an "other
   line";
4. a **header line**: its whitespace-separated words are exactly `Date Description Debit
   Credit Balance`. It sets the *anchors*: for each of `Debit`, `Credit` and `Balance`, the
   position just after the word's last character. A later header line replaces the anchors.
5. an **opening balance** or **closing balance** line: after stripping, `Opening balance` or
   `Closing balance`, one or more spaces, and a balance amount;
6. a **transaction line**: starts at position 0 with `DD Mon` (two digits, a space, a month
   abbreviation as above) followed by a space;
7. a **continuation line**: starts with a space and comes directly after a transaction line or
   another continuation line (ignored lines of kinds 1 and 2 in between do not break the chain);
8. anything else is an "other line" and ignored.

## Amounts

An amount matches `[0-9]+\.[0-9]{2}` or `[0-9]{1,3}(,[0-9]{3})+\.[0-9]{2}` (thousands separators
are optional but, if used, correct: `1234.56` and `1,234.56` are fine, `12,34.56` and `1234,567.00`
are not). A balance amount may also end with
`-`, which makes it negative (`25.00-` is -25.00).

## Transactions

The *tokens* of a transaction line are its maximal runs of non-space characters, each with its
start and end position. Starting from the last token and moving left, every token that is an
amount (a balance amount, so `-` allowed) is an *amount token*; stop at the first token that is
not. The other tokens after `DD Mon` form the description: the text from the end of `Mon` to the
start of the first amount token, stripped, with whitespace runs collapsed to single spaces.

Each amount token goes to the column (`Debit`, `Credit`, `Balance`) whose anchor is nearest to
the token's end position (absolute difference). Then:

- error `"layout"`: no header line seen yet, an amount token equally near two anchors, two
  tokens in the same column, no amount tokens, or a `-` on a token that is not in the Balance
  column;
- error `"amount"`: not exactly one of Debit and Credit present;
- error `"date"`: no valid period line seen yet, or the day and month (in the year that puts the
  date inside the period, both ends inclusive) do not give a date inside the period;
- error `"opening"`: no opening balance line seen yet.

These are checked in the order listed; a line gets only the first error, and a transaction with
any of these errors is dropped (it does not change the running balance; its continuation lines
are dropped too).

Valid transactions have `amount` = the credit, or minus the debit. The running balance starts at
the opening balance and each valid transaction adds its amount. If the transaction shows a
balance, it is compared with the running balance: a difference is error `"balance"` (the
transaction is still kept) and the running balance continues from the shown balance.

A continuation line adds its stripped, whitespace-collapsed text to the description of its
transaction, separated by one space (no space if the description is still empty).

**Opening balance**: sets the opening balance and the running balance (if a second opening
balance line appears, it is error `"opening"` and ignored). **Closing balance**: if the shown
amount differs from the running balance at that point, error `"closing"`; the closing balance is
the shown amount either way.

## Result

`parse_statement` returns `Statement(opening, closing, transactions, errors)`: `opening` and
`closing` are the amounts of the opening and closing lines (`None` if absent), `transactions`
the valid transactions in line order as `Transaction(line, date, description, amount, balance)`
(`balance` the shown balance or `None`), and `errors` a list of `(line_number, code)` in line
order.
