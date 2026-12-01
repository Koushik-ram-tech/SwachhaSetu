export function ReportWastePage() {
  return (
    <section className="mx-auto grid max-w-lg gap-4">
      <div>
        <p className="app-page-kicker">Planned</p>
        <h1 className="app-page-title">Report waste</h1>
        <p className="app-page-lead">
          Photograph upload, location, and an advisory litter detector arrive in a later stage. This form is a layout
          preview and does not send a complaint.
        </p>
      </div>
      <form className="surface grid gap-4 p-5" onSubmit={(event) => event.preventDefault()}>
        <label className="grid gap-1 text-sm">
          Photograph
          <input type="file" accept="image/*" disabled />
        </label>
        <label className="grid gap-1 text-sm">
          Location
          <input value="" placeholder="Confirm location in a later stage" disabled readOnly />
        </label>
        <label className="grid gap-1 text-sm">
          Notes
          <textarea rows={3} disabled placeholder="Optional notes will be added later." />
        </label>
        <button className="btn btn-primary disabled:opacity-60" type="submit" disabled>
          Submit
        </button>
      </form>
      <p className="text-sm text-teal">No operational sample data is shown on this page.</p>
    </section>
  )
}
