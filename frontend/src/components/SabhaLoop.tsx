import { useI18n } from '../i18n'

export function SabhaLoop() {
  const { t } = useI18n()

  return (
    <section className="mx-auto max-w-[1240px] px-4 py-14 sm:px-8">
      <h2 className="text-center font-display text-3xl font-bold text-ink sm:text-4xl">
        {t.sabhaLoop.title}
      </h2>
      <div className="mt-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {t.sabhaLoop.steps.map((step, idx) => (
          <div key={idx} className="rounded-card bg-cardbg p-6">
            <div className="font-kn text-sm font-semibold text-muted">{step.kn}</div>
            <h3 className="mt-1 font-display text-2xl font-bold text-ink">{step.title}</h3>
            <p className="mt-2 text-sm text-muted">{step.desc}</p>
          </div>
        ))}
      </div>
    </section>
  )
}
