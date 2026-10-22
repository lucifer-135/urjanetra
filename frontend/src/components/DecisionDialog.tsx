import * as Dialog from "@radix-ui/react-dialog";
import { useId, useState } from "react";

type DecisionDialogProps = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description?: string;
  /** When set, the dialog asks for a reason and cannot be confirmed without one. */
  reasonLabel?: string;
  confirmLabel: string;
  pending: boolean;
  onConfirm: (reason: string | null) => void;
};

/** Confirms a decision that needs a second look: Reject (with a reason) or Reset demo. */
export function DecisionDialog({
  open,
  onOpenChange,
  title,
  description,
  reasonLabel,
  confirmLabel,
  pending,
  onConfirm,
}: DecisionDialogProps) {
  const [reason, setReason] = useState("");
  const reasonId = useId();
  const needsReason = reasonLabel !== undefined;
  const ready = !pending && (!needsReason || reason.trim() !== "");

  return (
    <Dialog.Root
      open={open}
      onOpenChange={(next) => {
        if (!next) setReason("");
        onOpenChange(next);
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 bg-forest/40" />
        <Dialog.Content
          aria-describedby={undefined}
          className="fixed top-1/2 left-1/2 w-[min(92vw,520px)] -translate-x-1/2 -translate-y-1/2 rounded-panel border border-rule bg-paper p-6 shadow-lg"
        >
          <Dialog.Title className="font-display text-[21px] leading-7 font-semibold">
            {title}
          </Dialog.Title>
          {description !== undefined && <p className="mt-3 max-w-[72ch]">{description}</p>}
          <form
            className="mt-4"
            onSubmit={(event) => {
              event.preventDefault();
              if (ready) onConfirm(needsReason ? reason.trim() : null);
            }}
          >
            {needsReason && (
              <>
                <label htmlFor={reasonId} className="block text-base">
                  {reasonLabel}
                </label>
                <textarea
                  id={reasonId}
                  value={reason}
                  onChange={(event) => setReason(event.target.value)}
                  rows={3}
                  className="mt-2 w-full rounded-control border border-rule bg-paper p-2"
                />
              </>
            )}
            <div className="mt-6 flex flex-wrap gap-3">
              <button
                type="submit"
                disabled={!ready}
                className="min-h-11 rounded-control border border-brick bg-paper px-4 py-2 font-medium text-brick disabled:cursor-not-allowed disabled:opacity-50"
              >
                {confirmLabel}
              </button>
              <Dialog.Close className="min-h-11 rounded-control border border-rule bg-paper px-4 py-2 font-medium text-forest">
                Cancel
              </Dialog.Close>
            </div>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
