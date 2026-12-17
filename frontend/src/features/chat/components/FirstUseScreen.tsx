import { Upload, Sparkles, FileText, Info } from 'lucide-react'
import type { ReactNode } from 'react'

interface FirstUseScreenProps {
  uploadZone: ReactNode
}


const workflow = [
  {
    title: 'Upload',
    description: 'Add PDFs and wait until they are ready.',
  },
  {
    title: 'Ask',
    description: 'Choose your sources and ask a question.',
  },
  {
    title: 'Verify',
    description: 'Select a cited page to inspect the evidence.',
  },
]

export function FirstUseScreen({
  uploadZone,
}: FirstUseScreenProps) {
  return (
    <div className="flex min-h-full items-center justify-center px-6 py-12 lg:px-10">
      <div className="grid w-full max-w-5xl items-center gap-8 xl:grid-cols-[1.2fr_1fr]">
        <section className="space-y-6">
          <div className="space-y-3">
            <span className="text-xs font-semibold uppercase tracking-widest text-primary">
              Get started
            </span>

            <h1 className="text-4xl font-semibold leading-tight tracking-tight sm:text-5xl">
              Ask your PDFs.
              <br />
              Check the source.
            </h1>

            <p className="max-w-md text-sm leading-relaxed text-muted-foreground">
              Upload a document, ask a question in plain language,
              and verify the answer on the original page.
            </p>
          </div>

          <div className="flex min-h-48 flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-primary/40 bg-background p-6">
            <div className="flex size-11 items-center justify-center rounded-xl bg-accent text-primary">
              <Upload className="size-5" />
            </div>

            <p className="text-sm font-medium">
              Drag and drop PDF files here
            </p>
            {uploadZone}
          </div>

          <div className="flex items-start gap-2 text-xs leading-relaxed text-muted-foreground">
            <Info className="mt-0.5 size-4 shrink-0" />

            <p>
              Your PDFs become searchable after indexing.
              You will see them in your knowledge base.
            </p>
          </div>
        </section>

        <section className="space-y-3">
          <div className="space-y-3 rounded-xl border bg-viewer p-4">
            <div className="flex items-center gap-2 text-xs font-semibold tracking-wide text-primary">
              <LayersLabel />
              HOW ANSWERS ARE VERIFIED
            </div>

            <div className="space-y-2 rounded-lg border bg-background p-4">
              <div className="flex items-center gap-2 text-xs text-muted-foreground">
                <Sparkles className="size-3 text-primary" />
                Example answer
              </div>

              <p className="text-sm font-medium">
                The nightly hotel cap is EUR 85.
              </p>

              <div className="flex items-center gap-2 text-xs">
                <FileText className="size-3 text-muted-foreground" />
                <span className="text-muted-foreground">
                  Travel Policy.pdf
                </span>
                <span className="text-primary underline">
                  Page 2
                </span>
              </div>
            </div>

            <div className="space-y-3 rounded-lg border bg-white p-4 text-slate-900">
              <p className="text-[10px] font-medium uppercase tracking-wide text-slate-500">
                Original PDF / Page 2
              </p>

              <h3 className="font-serif text-lg">
                2. Accommodation
              </h3>

              <p className="border-l-2 border-evidence bg-evidence-muted p-2 font-serif text-sm leading-relaxed">
                The maximum hotel reimbursement for employees
                is EUR 85 per night.
              </p>
            </div>
          </div>

          <div className="space-y-4 rounded-xl border bg-background p-4">
            {workflow.map((step, index) => (
              <div key={step.title} className="flex items-start gap-3">
                <span className="rounded-md bg-accent px-2 py-1 text-xs font-medium text-primary">
                  {String(index + 1).padStart(2, '0')}
                </span>

                <div className="space-y-0.5">
                  <p className="text-xs font-semibold">
                    {step.title}
                  </p>

                  <p className="text-xs text-muted-foreground">
                    {step.description}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </section>
      </div>
    </div>
  )
}

function LayersLabel() {
  return <Sparkles className="size-4" aria-hidden="true" />
}