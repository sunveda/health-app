import { createCompositionRoot } from "../../core/composition-root";
import { Section, StatusList } from "../../features/StatusList";
export const metadata = { title: "健康" };
export default function Health() {
  const adapters = createCompositionRoot();
  return (
    <>
      <h1>健康</h1>
      <Section title="健康データ">
        <StatusList
          rows={[
            [
              "端末の健康データ",
              adapters.healthDataSource.capabilitySnapshot().availability,
            ],
            ["同期", adapters.wellnessSync.featureFlag],
          ]}
        />
      </Section>
      <Section title="臨床文書">
        <StatusList
          rows={[["文書の取り込み", adapters.clinicalPipeline.status]]}
        />
      </Section>
    </>
  );
}
