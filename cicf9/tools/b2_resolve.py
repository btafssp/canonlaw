"""raw page records -> resolved entries b2/pNNN.json + logs/b2-numcheck-KIND.tsv
usage: b2_resolve.py KIND(B|C) first_col pages..."""
from resolve import main

if __name__=='__main__':
    main('b2', lastN=93)
