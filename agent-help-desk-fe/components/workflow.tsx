import { Check, GitBranch, LockKeyhole, Search, ShieldCheck, Sparkles, Wrench } from "lucide-react";

const baseSteps = [
  { key: "classify_request", label: "Phân loại", icon: GitBranch },
  { key: "retrieve_policy", label: "Tra policy", icon: Search },
  { key: "create_action_plan", label: "Lập kế hoạch", icon: Sparkles },
  { key: "assess_risk", label: "Risk gate", icon: LockKeyhole },
  { key: "execute_actions", label: "Thực thi", icon: Wrench },
  { key: "finalize_response", label: "Hoàn tất", icon: Check },
];
const approvalStep = { key: "human_approval", label: "Phê duyệt", icon: ShieldCheck };

export function Workflow({ trace, approvalRequired = false, running = false }: { trace: string[]; approvalRequired?: boolean; running?: boolean }) {
  // The human gate only exists on high-risk paths, so it is shown only when the case needed it.
  const steps = approvalRequired || trace.includes(approvalStep.key)
    ? [...baseSteps.slice(0, 4), approvalStep, ...baseSteps.slice(4)]
    : baseSteps;
  const lastDone = steps.reduce((last, step, index) => (trace.includes(step.key) ? index : last), -1);
  const finished = trace.includes("finalize_response");

  return (
    <ol className="workflow" aria-label="LangGraph execution trace">
      {steps.map((step, index) => {
        const complete = trace.includes(step.key);
        // A rejected case jumps from the approval gate straight to finalize, so "current"
        // is the first step after the last completed one, and only while still running.
        const current = !finished && !complete && index === lastDone + 1 && (lastDone >= 0 || running);
        const Icon = step.icon;
        return (
          <li className="workflow-item" key={step.key} aria-current={current ? "step" : undefined}>
            <div className={`workflow-node ${complete ? "complete" : ""} ${current ? "current" : ""}`}>
              <Icon size={17} aria-hidden="true" />
            </div>
            <span>{step.label}<span className="sr-only">{complete ? " (xong)" : current ? " (đang chạy)" : ""}</span></span>
            {index < steps.length - 1 && <i className={complete ? "complete" : ""} aria-hidden="true" />}
          </li>
        );
      })}
    </ol>
  );
}
