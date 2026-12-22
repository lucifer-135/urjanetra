import { useId } from "react";

type SegmentedProps<Value extends string> = {
  /** What the choice is about, for screen readers. */
  legend: string;
  options: readonly { value: Value; label: string }[];
  value: Value;
  onChange: (value: Value) => void;
};

/**
 * Two or three choices side by side, one of them on: Story or Live, one day or a week. They are
 * radio buttons, so the arrow keys move between them. `value` stays the owner's: a choice that
 * needs the server's agreement first does not look made until it is.
 */
export function Segmented<Value extends string>({
  legend,
  options,
  value,
  onChange,
}: SegmentedProps<Value>) {
  const name = useId();
  return (
    <fieldset className="flex shrink-0 rounded-control border border-rule bg-paper p-0.5">
      <legend className="sr-only">{legend}</legend>
      {options.map((option) => (
        <label
          key={option.value}
          className="flex min-h-10 cursor-pointer items-center rounded-chip px-3 font-medium whitespace-nowrap text-forest has-checked:bg-forest has-checked:text-paper has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-forest not-has-checked:hover:bg-mist"
        >
          <input
            type="radio"
            name={name}
            value={option.value}
            checked={option.value === value}
            onChange={() => onChange(option.value)}
            className="sr-only"
          />
          {option.label}
        </label>
      ))}
    </fieldset>
  );
}
