import { Check, GitBranch, LockKeyhole, Search, Sparkles, Wrench } from "lucide-react";

const steps = [
  { key: "classify_request", label: "Phân loại", icon: GitBranch },
  { key: "retrieve_policy", label: "Tra policy", icon: Search },
  { key: "create_action_plan", label: "Lập kế hoạch", icon: Sparkles },
  { key: "assess_risk", label: "Risk gate", icon: LockKeyhole },
  { key: "execute_actions", label: "Thực thi", icon: Wrench },
  { key: "finalize_response", label: "Hoàn tất", icon: Check },
];

export function Workflow({ trace }: { trace: string[] }) {
  return (
    <div className="workflow" aria-label="LangGraph execution trace">
      {steps.map((step, index) => {
        const complete = trace.includes(step.key);
        const current = !complete && index > 0 && trace.includes(steps[index - 1].key);
        const Icon = step.icon;
        return (
          <div className="workflow-item" key={step.key}>
            <div className={`workflow-node ${complete ? "complete" : ""} ${current ? "current" : ""}`}>
              <Icon size={17} />
            </div>
            <span>{step.label}</span>
            {index < steps.length - 1 && <i className={complete ? "complete" : ""} />}
          </div>
        );
      })}
    </div>
  );
}
