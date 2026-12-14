import { ProsePage } from "@/components/marketing/prose-page";
import { marketingMetadata } from "@/lib/marketing/metadata";

export const metadata = marketingMetadata("Strategy Labs research-build terms", "Understand the intended research-only use of Strategy Labs and its current limits. These draft terms require operator and legal review before production publication.", "/terms");

export default function TermsPage(): React.JSX.Element {
  return <ProsePage title="Terms for a research build." intro="This plain-language draft describes the intended use of the current simulation workspace. It does not identify a legal entity, set jurisdiction-specific terms or replace legal review." sections={[
    { id: "service", title: "Research service", body: <><p>Strategy Labs provides software for configuring trading rules, evaluating historical pool data and reviewing simulated outcomes. It is not a brokerage, exchange, wallet custodian or order-routing service.</p><p>Availability depends on the software version, operator configuration, cached history and service environment.</p></> },
    { id: "permitted", title: "Your use", body: <><p>Use the service only for lawful research. Do not attempt to bypass access controls, disrupt the service, misuse provider credentials or treat another person’s private runs as your own.</p><p>Keep your guest browser session secure. The application may limit or change access as the build develops.</p></> },
    { id: "outputs", title: "Data and simulated outputs", body: <><p>Market data availability can be incomplete and simulated results depend on the selected inputs and model assumptions. Verify important information independently.</p><p>Outputs are not investment advice, a recommendation, a promise of execution or a guarantee of future performance.</p></> },
    { id: "ownership", title: "Strategies and access", body: <><p>Saved strategies and runs are associated with an application guest or authenticated session as implemented by the deployment. A lost or expired session may make guest data unavailable.</p><p>Do not submit information you do not have permission to use. This build does not define paid subscription entitlements.</p></> },
    { id: "limits", title: "Development status", body: <><p>The application remains under development. Features may be changed, unavailable or removed. Source-level presence is not a service availability commitment.</p><p>Do not rely on this research build for time-critical decisions, live account protection, recordkeeping required by law or financial execution.</p></> },
    { id: "review", title: "Operator review required", body: <><p>The project has not supplied a contracting legal entity, governing law, formal dispute process or legal contact. The operator must add accurate service and jurisdiction details and obtain counsel review before presenting these draft terms as binding.</p><p>Last source review: 12 December 2026.</p></> },
  ]} cta={false} />;
}
