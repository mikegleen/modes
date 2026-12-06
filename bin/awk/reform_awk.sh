goawk -i 'csv header' 'BEGIN{print "Serial,hxw"}
                    {if (! $3)
                        printf "JB1119.%s\n", @"Serial"
                     else
                        printf "JB1119.%s,%s x %s mm\n", @"Serial", @"height", @"width"}' $1
