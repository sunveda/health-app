"""Japanese, terminal-only walkthrough of the bundled synthetic expense previews."""

from __future__ import annotations

from typing import Any

from eligibility import SYNTHETIC_RULES_VERSION

STATUS_LABELS = {
    "ready_for_export": "プレビューを確認できます",
    "review_required": "明細の確認が必要です",
    "not_available": "対象となる金額がありません",
}
DISPOSITION_LABELS = {
    "included": "集計対象",
    "excluded_category": "対象外の区分",
    "zero_net": "補填後の金額が0円",
    "review_required": "要確認",
}
REASON_LABELS = {
    "undocumented": "必要な記録がありません",
    "unknown_category": "区分を確認してください",
    "negative_amount": "負の金額を確認してください",
    "over_reimbursed": "補填額が支払額を超えています",
}


def show_details(preview: dict[str, Any], destination: str = "この端末のコンソール") -> None:
    status = preview["calculationStatus"]
    print(f'\n{preview["titleJa"]} ｜ {preview["taxYear"]}年 ｜ {preview["caseId"]}')
    print(STATUS_LABELS[status])
    label = "暫定小計" if status == "review_required" else "集計額"
    print(f'{label} {preview["eligibleAmountJpy"]:,}円')
    if not preview["lines"]:
        print("このサンプルには明細がありません。")
    for line in preview["lines"]:
        disposition = DISPOSITION_LABELS[line["disposition"]]
        if line["reviewReason"]:
            disposition += f'（{REASON_LABELS[line["reviewReason"]]}）'
        print(f'{line["lineId"]} ｜ {disposition}')
        print(f'  支払額 {line["amountJpy"]:,}円 ｜ 補填額 {line["reimbursedJpy"]:,}円'
              f' ｜ 集計対象額 {line["eligibleAmountJpy"]:,}円')
    print(f"判定ルール {SYNTHETIC_RULES_VERSION} ｜ 表示先 {destination}")


def review_session(previews: dict[str, dict[str, Any]], selected: str | None) -> None:
    choices = {str(i): case_id for i, case_id in enumerate(previews, start=1)}
    print("医療費サンプルの確認")
    print("架空の明細と仮の判定ルールを使った操作例です。税務申告には使用できません。")
    while True:
        if selected is None:
            for number, case_id in choices.items():
                case = previews[case_id]
                print(f'{number}. {case["titleJa"]} ｜ {STATUS_LABELS[case["calculationStatus"]]}')
            choice = input("番号で選択 / q 終了 > ").strip().lower()
            if choice == "q":
                return
            if choice not in choices:
                print("一覧にある番号を入力してください。")
                continue
            selected = choices[choice]

        preview = previews[selected]
        show_details(preview)
        ready = preview["calculationStatus"] == "ready_for_export"
        acknowledged = False
        while True:
            options = "b 一覧へ戻る / q 終了"
            if ready:
                step = "p 出力プレビューを表示 / c 確認を取り消す" if acknowledged else "a 注意事項を理解しました"
                options = f"{step} / {options}"
            command = input(options + " > ").strip().lower()
            if command == "q":
                return
            if command == "b":
                selected = None
                break
            if ready and command == "a" and not acknowledged:
                acknowledged = True
                print("このサンプルの注意事項を確認しました。")
            elif ready and acknowledged and command == "p":
                print(f'出力プレビュー（見本） ｜ {preview["taxYear"]}年 ｜ {preview["eligibleAmountJpy"]:,}円')
                for line in preview["lines"]:
                    if line["disposition"] == "included":
                        print(f'  {line["lineId"]} ｜ {line["eligibleAmountJpy"]:,}円')
                print(f"判定ルール {SYNTHETIC_RULES_VERSION} ｜ 表示先 この端末のコンソール")
                print("この見本は表示専用です。")
            elif ready and acknowledged and command == "c":
                acknowledged = False
                show_details(preview)
            else:
                print("表示された操作から選んでください。")
