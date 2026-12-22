import * as Dialog from "@radix-ui/react-dialog";

export function AboutDialog() {
  return (
    <Dialog.Root>
      <Dialog.Trigger className="inline-flex min-h-6 items-center font-medium text-forest underline underline-offset-2 hover:decoration-2 print:hidden">
        About this demo
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-forest/40 data-[state=closed]:animate-overlay-out data-[state=open]:animate-overlay-in" />
        <Dialog.Content className="fixed top-1/2 left-1/2 z-50 w-[min(92vw,560px)] -translate-x-1/2 -translate-y-1/2 rounded-panel border border-rule bg-paper p-6 shadow-lg data-[state=closed]:animate-dialog-out data-[state=open]:animate-dialog-in">
          <Dialog.Title className="font-display text-[21px] leading-7 font-semibold">
            About this demo
          </Dialog.Title>
          <div className="mt-4 max-w-[72ch] space-y-3 text-base">
            <p>
              UrjaNetra is an energy co-pilot for induction foundries. This prototype runs on a
              simulated plant, Demo Foundry A, over 16 weeks: 4 weeks of learning the plant's normal
              pattern, then 12 weeks of improvements.
            </p>
            <p>
              Every number comes from the plant simulator, not from a real factory. A label next to
              a number says where it came from: Simulated, Projected, Verified in simulation or
              Measured.
            </p>
            <p>
              "Viewing as" shows the dashboard as the owner, the supervisor or an operator would see
              it. It is not a login.
            </p>
          </div>
          <Dialog.Close className="mt-6 rounded-control border border-rule bg-paper px-4 py-2 font-medium text-forest not-disabled:hover:border-lichen not-disabled:hover:bg-mist">
            Close
          </Dialog.Close>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
