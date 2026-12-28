import type { ComponentPropsWithoutRef } from "react";

type Props = Pick<
  ComponentPropsWithoutRef<"select">,
  "id" | "name" | "aria-describedby" | "aria-label" | "onChange"
> & {
  label: string;
  value: string;
  options: [string, string][];
};

// Native closed selects cannot wrap. Keep one accessible control and repeat
// its selected text visually only when the label has little space.
export function FixtureSelect({ label, value, options, ...props }: Props) {
  return (
    <label className="case-select">
      {label}
      <select {...props} autoComplete="off" value={value}>
        {options.map(([key, text]) => (
          <option key={key} value={key}>
            {text}
          </option>
        ))}
      </select>
      <span className="selected-choice" aria-hidden="true">
        {options.find(([key]) => key === value)?.[1]}
      </span>
    </label>
  );
}
