import { createCompositionRoot } from "../../core/composition-root";
import { purposes, purposeUrl } from "../../core/purposes";
import { Section, StatusList } from "../../features/StatusList";
export const metadata = { title: "設定" };
export default function Settings() {
  const adapters = createCompositionRoot();
  return (
    <>
      <h1>設定</h1>
      <Section title="本人確認">
        <StatusList
          rows={[
            ["ログイン", adapters.identitySession.status],
            ["カードの読み取り", adapters.nfcCapability.status],
          ]}
        />
        {adapters.identitySession.status === "not_configured" && (
          <div>
            <h3 id="identity-availability" tabIndex={-1}>
              本人確認がまだ利用できない理由
            </h3>
            <p>
              公的な本人確認サービスを利用するには、公式仕様の確認と利用登録、個人情報の取り扱いと安全性の審査が必要です。このポータルではまだ準備中です。
            </p>
            <p>
              カードの提示や個人番号の入力は不要です。本人確認を行わずに、
              <a href="/expenses">架空の医療費明細</a>を確認できます。
            </p>
            <ul>
              <li>
                <a href={purposeUrl("purpose.identity.pairwise-session")}>
                  本人確認とログインの利用目的を確認
                </a>
              </li>
              <li>
                <a
                  href={purposeUrl("purpose.identity.individual-number-review")}
                >
                  マイナンバーの取り扱いを確認
                </a>
              </li>
            </ul>
          </div>
        )}
      </Section>
      {adapters.identitySession.status === "not_configured" && (
        <section className="card" aria-labelledby="account-session">
          <h2 id="account-session">アカウントのログイン状況</h2>
          <dl className="status-list">
            <div>
              <dt>このブラウザのログイン方法</dt>
              <dd>ログインしていません</dd>
            </div>
            <div>
              <dt>ログイン中の端末</dt>
              <dd>アカウントに接続していないため確認できません</dd>
            </div>
          </dl>
          <p>このブラウザではログアウトの操作は不要です。</p>
          <details>
            <summary>アカウントへのログインと本人確認の違い</summary>
            <p>
              パスキーやメールのワンタイムコードによるログインは、現在利用できません。
              将来導入された場合も、確認できるのはこのアプリのアカウントへのアクセスだけです。
              マイナンバーカードによる本人確認は別の手続きです。
            </p>
            <a href="#identity-availability">本人確認の準備状況を確認する</a>
          </details>
        </section>
      )}
      <Section title="プライバシー">
        <StatusList
          rows={[
            ["同意の記録", adapters.consentStore.status],
            ["クラッシュレポート", adapters.crashReporter.status],
            ["利用状況の送信", adapters.telemetryPolicy.status],
          ]}
        />
      </Section>
      <section className="card" aria-labelledby="data-deletion">
        <h2 id="data-deletion" tabIndex={-1}>
          データの削除
        </h2>
        <p>
          現在、このポータルから実際のアカウントや保存済みデータの削除を依頼することはできません。
          架空の文書で、削除の流れを試せます。
        </p>
        <a href="/settings/data-deletion">架空の文書で削除を試す</a>
      </section>
      <Section title="データの利用目的">
        <p>
          各機能で予定している用途を確認できます。この一覧を開いても同意は記録されません。
        </p>
        {Object.entries(purposes).map(([id, purpose]) => (
          <div className="line" key={id}>
            <h3 id={id} tabIndex={-1}>
              {purpose.title}
            </h3>
            <p>{purpose.description}</p>
            <small>
              目的ID <code lang="en">{id}</code>
            </small>
          </div>
        ))}
      </Section>
    </>
  );
}
