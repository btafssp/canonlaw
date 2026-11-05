import pypdfium2 as pdfium, sys
pdf=pdfium.PdfDocument(sys.argv[1]); print('pages',len(pdf))
scale=float(sys.argv[3]) if len(sys.argv)>3 else 1.2
for i in range(len(pdf)):
    pdf[i].render(scale=scale).to_pil().save(f'{sys.argv[2]}/pg{i+1:02d}.png')
