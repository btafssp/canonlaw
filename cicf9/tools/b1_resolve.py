"""raw page records -> resolved entries b1/pNNN.json + logs/b1-numcheck-KIND.tsv
usage: b1_resolve.py KIND(B|C) first_col pages..."""
from resolve import main

if __name__=='__main__':
    main('b1')
