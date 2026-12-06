from io import BytesIO
from django.core.management.base import BaseCommand, CommandError

class Command(BaseCommand):
    help = 'Verify Matplotlib and WeasyPrint using an internal sample. Does not save a report.'

    def handle(self, *args, **options):
        import base64
        import matplotlib
        matplotlib.use('Agg')
        from matplotlib import pyplot as plt
        from weasyprint import HTML
        image = BytesIO()
        fig, ax = plt.subplots(figsize=(4,2))
        ax.plot([1,2,3], [10,30,20])
        ax.set_title('Installation check: sample data')
        fig.savefig(image, format='png', bbox_inches='tight')
        plt.close(fig)
        chart = base64.b64encode(image.getvalue()).decode('ascii')
        pdf = HTML(string=f'<h1>SRE Intern Portal</h1><p>Local PDF installation check.</p><img src="data:image/png;base64,{chart}">').write_pdf()
        if not pdf.startswith(b'%PDF-'):
            raise CommandError('PDF output was invalid.')
        self.stdout.write(self.style.SUCCESS(f'Matplotlib and WeasyPrint OK ({len(pdf)} bytes).'))
