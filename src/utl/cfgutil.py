# import codecs
from __future__ import annotations
from colorama import Fore, Style
# import csv
# import os
import re
import sys

# import yaml
from ruamel.yaml import YAML
import ruamel.yaml.constructor

# noinspection PyPep8Naming
import xml.etree.ElementTree as ET

from utl import cfg
from utl.cfg import DEFAULT_MDA_CODE, ARG_SERIAL, ARG_VERBOSE
from utl.normalize import normalize_id, datefrommodes
from utl.exhibition_list import get_inverted_exhibition_dict, ExhibitionTuple

yaml = YAML(typ='safe')   # default, if not specfied, is 'rt' (round-trip)

# The difference between the 'attrib' command and the attribute statement:
# The 'attrib' command is just like the column command except that the value of
# the attribute given in the attribute statement is extracted.
# The 'attribute' statement is also used in the case of the 'ifattrib' command
# to name the attribute to test against the 'value' statement.
# Note that the 'ifattrib' command is redundant: You can use the 'if'
# statement with an appropriate xpath like .[@elementtype="ephemera"].


def trace(level, verbose, template, *args, color=None):
    if verbose >= level:
        if color:
            print(f'{color}{template.format(*args)}{Style.RESET_ALL}')
        else:
            print(template.format(*args))


def red(msg):
    return f'{Fore.RED}{msg}{Style.RESET_ALL}'


def yellow(msg):
    return f'{Fore.YELLOW}{msg}{Style.RESET_ALL}'


class Cmd:
    """
    Define the configuration commands. This is the value of the "cmd:" statement.

    IMPORTANT: Variables that are not literal commands must be prefaced with
    the "_" character to separate them from variables that are literal commands.
    Details are to be found in the Sphinx documentation for this project.
    """
    ATTRIB = 'attrib'
    COLUMN = 'column'
    CONSTANT = 'constant'
    MULTIPLE = 'multiple'
    COPY = 'copy'
    COUNT = 'count'
    DELETE = 'delete'
    DELETE_ALL = 'delete_all'
    GLOBAL = 'global'
    ITEMS = 'items'
    KEYWORD = 'keyword'
    LOCATION = 'location'
    REPRODUCTION = 'reproduction'
    REPRODUCTION_LIST = 'reproduction_list'
    # "IF" commands follow:
    IF = 'if'  # if text is present
    IFCOLUMNEQ = 'ifcolumneq'  # csv2xml only
    IFELT = 'ifelt'  # if the element is present
    IFNOTELT = 'ifnotelt'  # if the element is not present
    IFNOT = 'ifnot'  # if the element doesn't exist or text is not present
    IFATTRIB = 'ifattrib'  # requires attribute statement
    IFATTRIBEQ = 'ifattribeq'  # requires attribute and value statements
    IFATTRIBNOTEQ = 'ifattribnoteq'  # requires attribute and value statements
    IFCONTAINS = 'ifcontains'  # requires value statement
    IFEQ = 'ifeq'  # if the elt text equals the value statement
    IFNOTEQ = 'ifnoteq'  # if the elt text does not equal the value statement
    IFANYEQ = 'ifanyeq'  # for elements that occur more than once like previous locations
    IFNOTANYEQ = 'ifnotanyeq'
    IFEXHIB = 'ifexhib'
    IFNOEXHIB = 'ifnoexhib'
    # Commands that do not produce a column in the output CSV file
    _CONTROL_CMDS = (IF, IFNOT, IFEQ, IFNOTEQ, IFATTRIB, GLOBAL, IFCOLUMNEQ,
                     IFCONTAINS, IFATTRIBEQ, IFATTRIBNOTEQ, IFELT, IFNOTELT,
                     IFANYEQ, IFNOTANYEQ, IFEXHIB, IFNOEXHIB)
    _NEEDVALUE_CMDS = (KEYWORD, IFEQ, IFNOTEQ, IFATTRIBEQ, IFATTRIBNOTEQ,
                       IFCOLUMNEQ, IFCONTAINS, CONSTANT, IFEXHIB, IFANYEQ, IFNOTANYEQ)
    _NEEDXPATH_CMDS = (ATTRIB, COLUMN, CONSTANT, COUNT, ITEMS, IF, IFNOT,
                       IFELT, IFEQ, IFNOTEQ, IFCONTAINS, IFATTRIB, IFATTRIBEQ,
                       IFATTRIBNOTEQ, KEYWORD, MULTIPLE, IFNOTELT, IFANYEQ, IFNOTANYEQ,
                       DELETE, DELETE_ALL)

    @staticmethod
    def get_needxpath_cmds():
        return Cmd._NEEDXPATH_CMDS

    @staticmethod
    def get_needvalue_cmds():
        return Cmd._NEEDVALUE_CMDS

    @staticmethod
    def get_control_cmds():
        return Cmd._CONTROL_CMDS

    @staticmethod
    def validate_yaml_cmd(cmd):
        validlist = [getattr(Cmd, c) for c in dir(Cmd)
                     if isinstance(getattr(Cmd, c), str) and not c.startswith('_')
                     ]
        # print('validlist', validlist)
        valid = cmd in validlist
        if not valid:
            print(f'{cmd} is not a valid command.')
        return valid


class Stmt:
    """
    Define the configuration statements.

    IMPORTANT: Variables that are not literal statements must be prefaced with
    the "_" character to separate them from variables that are literal statements.
    This is because we do a dir(Stmt) to get a list of valid statements,
    excluding those beginning with '_'.
    """
    ADD_MDA_CODE = 'add_mda_code'
    ASPECT = 'aspect'
    ATTRIBUTE = 'attribute'
    ATTRIBUTE_VALUE = 'attribute_value'
    CASE_SENSITIVE = 'case_sensitive'
    CHILD = 'child'
    CHILD_VALUE = 'child_value'
    COLUMN = 'column'
    COPY_COLUMN = 'copy_column'
    CMD = 'cmd'
    COLUMN_TITLE = 'column_title'
    DATE = 'date'
    DELIMITER = 'delimiter'
    DENORMALIZE = 'denormalize'
    ELEMENT = 'element'
    GROUP = 'group'
    IF_OTHER_COLUMN = 'if_other_column'
    IF_OTHER_COLUMN_VALUE = 'if_other_column_value'
    IF_TEMPLATE = 'if_template'
    INSERT_AFTER = 'insert_after'
    LOCATION_TYPE = 'location_type'  # "normal" and/or "current" also "move_to_normal"
    LOCATION_COLUMN = 'location_column'
    MULTIPLE_DELIMITER = 'multiple_delimiter'
    NORMALIZE = 'normalize'
    PARENT_PATH = 'parent_path'
    PERSON_NAME = 'person_name'
    PREFIXES = 'prefixes'
    REASON = 'reason'
    RECORD_TAG = 'record_tag'
    RECORD_ID_XPATH = 'record_id_xpath'
    REQUIRED = 'required'
    SERIAL = 'serial'
    SKIP_NUMBER = 'skip_number'
    SORT_NUMERIC = 'sort_numeric'
    SUBID_PARENT = 'subid_parent'
    SUBID_GRANDPARENT = 'subid_grandparent'
    TEMPLATE_DIR = 'template_dir'
    TEMPLATE_FILE = 'template_file'
    TEMPLATE_TITLE = 'template_title'
    TEMPLATES = 'templates'
    TITLE = 'title'
    VALUE = 'value'
    WIDTH = 'width'
    XPATH = 'xpath'
    XPATH2 = 'xpath2'

    @staticmethod
    def get_default_record_id_xpath():
        return cfg.DEFAULT_RECORD_ID_XPATH

    @staticmethod
    def get_default_record_tag():
        return cfg.DEFAULT_RECORD_TAG

    @staticmethod
    def validate_yaml_stmts(document):
        validlist = [getattr(Stmt, stmt) for stmt in dir(Stmt)
                     if not stmt.startswith('_')]
        valid = True
        for stmt in document:
            if stmt not in validlist:
                print(red(f'"{stmt}" is not a valid statement.'))
                valid = False
        return valid


class Config:
    __instance = None

    @staticmethod
    def get_default_prefix_padding():
        return cfg.DEFAULT_PREFIX_PADDING

    @staticmethod
    def get_config() -> Config:
        if Config.__instance is None:
            raise Exception('Config instance not created.')
        return Config.__instance

    @staticmethod
    def get_or_init_config():
        if Config.__instance is None:
            Config.__instance = Config()
        return Config.__instance

    @staticmethod
    def reset_config():
        """
        This is necessary when called by test_xml2csv
        :return: None
        """
        Config.__instance = None

    @staticmethod
    def set_location_doc(doc, args) -> str | None:
        doc['update_current'] = False
        doc['update_normal'] = False
        doc['move_to_normal'] = False
        loctype = doc[Stmt.LOCATION_TYPE]
        lt = loctype.upper().split()
        for t in lt:
            if t.startswith('C'):
                doc['update_current'] = True
            elif t.startswith('N'):
                doc['update_normal'] = True
            elif t.startswith('M'):
                doc['move_to_normal'] = True
            else:
                print(f'location type {t} ignored.')
        if doc['move_to_normal'] and doc['update_normal']:
            return 'Cannot mix "move_to_normal" with "normal" location type.'
        if Stmt.DATE not in doc:
            doc[Stmt.DATE] = args.date
        # print('set_location_doc', doc)
        return None

    def __init__(self, yamlcfgfile=None,
                 allow_required: bool = False, logfile=sys.stdout,
                 mdacode=DEFAULT_MDA_CODE, args=None):
        """

        :param yamlcfgfile: If None then only the default global values will
                            be initialized.
        :param args: the namespace of arguments returned by argparse
        :param allow_required: If True, allow the REQUIRED statement under the
                               COLUMN command. This only makes sense for
                               csv2xml.py.
        :returns: the Config instance or None if the YAML file is not given
        """

        def set_globals():
            for stmt in document:
                if stmt == Stmt.CMD:
                    pass
                elif stmt == Stmt.ADD_MDA_CODE:
                    self.add_mda_code = True
                elif stmt == Stmt.DELIMITER:
                    self.delimiter = document[stmt]
                elif stmt == Stmt.MULTIPLE_DELIMITER:
                    self.multiple_delimiter = document[stmt]
                elif stmt == Stmt.PREFIXES:
                    prefixes = yaml.load(document[stmt])
                    for key, value in prefixes.items():
                        self.prefixes[key.upper()] = int(value)
                elif stmt == Stmt.RECORD_ID_XPATH:
                    self.record_id_xpath = document[stmt]
                elif stmt == Stmt.RECORD_TAG:
                    self.record_tag = document[stmt]
                elif stmt == Stmt.SERIAL:
                    self.serial = document[stmt]
                elif stmt == Stmt.SKIP_NUMBER:
                    self.skip_number = True
                elif stmt == Stmt.SORT_NUMERIC:
                    self.sort_numeric = True
                elif stmt == Stmt.SUBID_GRANDPARENT:
                    self.subid_grandparent = document[stmt]
                elif stmt == Stmt.SUBID_PARENT:
                    self.subid_parent = document[stmt]
                elif stmt == Stmt.TEMPLATE_DIR:
                    self.template_dir = document[stmt]
                elif stmt == Stmt.TEMPLATE_FILE:
                    self.template_file = document[stmt]
                elif stmt == Stmt.TEMPLATE_TITLE:
                    self.template_title = document[stmt]
                elif stmt == Stmt.TEMPLATES:
                    templates = yaml.load(document[stmt])
                    self.templates = {key.lower(): value for key, value in
                                      templates.items()}
                else:
                    print(f'Unknown global statement, ignored: {stmt}.')
            if self.templates or self.template_title or self.template_dir:
                if not (self.templates and self.template_title and
                        self.template_dir):
                    raise ValueError('All of the global statements '
                                     'templates, template_title, and '
                                     'template_dir must be specified if one '
                                     'is.')
        # end def set_globals

        if Config.__instance is not None:
            raise ValueError("This class is a singleton!")
        Config.__instance = self
        cfg.config_instance = self  # kludge to avoid circular import
        # print(f'{cfg.config_instance=}')
        self.col_docs = []  # documents that generate columns
        self.ctrl_docs = []  # control documents
        self.delimiter = ','
        self.exhibition_inv_dict = None  # will map exhibition tuple to exhib #
        self.logfile = logfile
        self.mdacode = mdacode
        self.multiple_delimiter = '|'
        self.prefixes = {key.upper(): int(value) for key, value in
                         Config.get_default_prefix_padding().items()}
        self.record_tag = Stmt.get_default_record_tag()
        self.record_id_xpath = Stmt.get_default_record_id_xpath()
        self.serial = None
        if args is not None and ARG_SERIAL in args:
            self.serial = args.serial
        self.skip_number = False
        self.sort_numeric = False
        self.subid_parent = None
        self.subid_grandparent = None
        self.add_mda_code = False
        self.templates = None
        self.template_title = None
        self.template_dir = None
        self.template_file = None
        verbos = 1
        if args is not None and ARG_VERBOSE in args:
            verbos = args.verbose
        dump = verbos > 1
        self.verbose = verbos  # In some scripts the verbose= arg will override
        cfglist = _read_yaml_cfg(yamlcfgfile, dump=dump, logfile=logfile)
        valid = validate_yaml_cfg(cfglist, allow_required)
        if not valid:
            if verbos < 2:
                sys.tracebacklimit = 0
            raise ValueError(red('Config failed validation.'))
        for document in cfglist:
            cmd = document[Stmt.CMD]
            if cmd == Cmd.GLOBAL:
                set_globals()
            elif cmd == Cmd.LOCATION:
                err = Config.set_location_doc(document, args)
                if err:
                    yaml_error(document, logfile, dump, err)
                self.col_docs.append(document)
            elif cmd in Cmd.get_control_cmds():
                self.ctrl_docs.append(document)
            else:  # not control command
                self.col_docs.append(document)
            if cmd == Cmd.IFEXHIB:
                self.exhibition_inv_dict = get_inverted_exhibition_dict()
        for doc in self.col_docs:
            if self.subid_parent:
                xpath = doc[Stmt.XPATH]
                # print(f'{xpath=}')
                if not xpath.isalnum():
                    msg = red(f'ERROR: xpath in subid must be a simple tag name, not an '
                              f'xpath. title: {doc[Stmt.TITLE]}')
                    raise ValueError(msg)
            if Stmt.MULTIPLE_DELIMITER not in doc:
                doc[Stmt.MULTIPLE_DELIMITER] = self.multiple_delimiter

            if Stmt.IF_TEMPLATE in doc:
                if self.template_title is None:
                    msg = red(f'ERROR: The if_template: statement requires a template_title statement '
                              f'under the global command. Document: {doc[Stmt.TITLE]}')
                    raise ValueError(msg)
                doc[Stmt.IF_OTHER_COLUMN] = self.template_title
                doc[Stmt.IF_OTHER_COLUMN_VALUE] = doc[Stmt.IF_TEMPLATE]
        if len(self.ctrl_docs) and verbos:
            print("Config contains filtering commands.")

    def select(self, elem, include_list=None, exclude=False):
        return select(self, elem, include_list, exclude)


def new_subelt(doc, obj, idnum, verbos=1):
    """

    :param doc: The YAML document for this column (or constant)
    :param obj: The Object element
    :param idnum: Used for debugging
    :param verbos:
    :return: the new subelement we've created
    """
    # print(f'new_subelt: {doc[Stmt.TITLE]=}: {obj.tag=}')
    if Stmt.PARENT_PATH not in doc:
        return None
    # print(f'new_subelt: {doc[Stmt.TITLE]=}: {obj.tag=}')
    newelt = None
    title = doc[Stmt.TITLE]
    element = doc[Stmt.ELEMENT]
    insert_after = doc.get(Stmt.INSERT_AFTER)
    trace(3, verbos, 'new_subelt: {}, element={}, insert_after={} ',
          idnum, element, insert_after)
    parent = obj.find(doc[Stmt.PARENT_PATH])
    if parent is None:
        trace(1, verbos, '{}: Cannot find parent of {}, column {}: {}', idnum,
              doc[Stmt.XPATH], title, doc[Stmt.PARENT_PATH], color=Fore.YELLOW)
    elif insert_after is None:
        newelt = ET.SubElement(parent, element)
    elif insert_after == '':
        newelt = ET.Element(element)
        parent.insert(0, newelt)
    else:
        elts = list(parent)
        # print(f'{elts=}')
        insert_ix = None
        # Insert after the last element named in the insert_after statement.
        for n, e in enumerate(elts):
            # print(f'{n=} {e.tag=} {insert_after=}')
            if e.tag == insert_after:
                insert_ix = n + 1
        if insert_ix is None:
            trace(1, verbos, '{}: Cannot find insert_after element "{}", '
                  'inserting at end.', idnum, insert_after, color=Fore.YELLOW)
            newelt = ET.SubElement(parent, element)
        else:
            newelt = ET.Element(element)
            parent.insert(insert_ix, newelt)
    if newelt is not None:
        if Stmt.CHILD in doc:
            childelt = ET.SubElement(newelt, doc[Stmt.CHILD])
            childelt.text = doc.get(Stmt.CHILD_VALUE, '')
        # print(f'{doc[Stmt.TITLE]}: {newelt.tag=}')
    return newelt


def process_if_other_column(row, doc, title, verbose=1):
    """
    If the IF_OTHER_COLUMN statement is not present, return True to process this document.

    If the IF_OTHER_COLUMN_VALUE statement is present, then process this
    column if the values are equal. Otherwise, process this column if
    the value exists. Used by  the COLUMN and CONSTANT commands.

    :param row:
    :param doc:
    :param title:
    :param verbose:
    :return: True to process the document, False to skip it.
    """
    if Stmt.IF_OTHER_COLUMN not in doc:
        return True
    key_title = doc[Stmt.IF_OTHER_COLUMN]
    if Stmt.IF_OTHER_COLUMN_VALUE in doc:
        if_values = [val.strip() for val in doc[Stmt.IF_OTHER_COLUMN_VALUE].split("|")]
        if row[key_title] not in if_values:
            trace(3, verbose, 'Skipping col {} because {} not in {}', title, key_title, if_values)
            return False
    else:
        # print(f'process... {title=} {key_title=} “{row[key_title]=}”')
        if not row[key_title]:
            return False
    return True


def select_ifnoexhib(objelem):
    """
    Select if this object has never been in an exhibition.
    :param objelem:
    :return:
    """
    elements = objelem.findall('./Exhibition')
    # print(f'{elements=}')
    if elements is None:
        return True
    for element in elements:
        datebegin = element.find('./Date/DateBegin')
        if datebegin is None or not datebegin.text:
            # We are assuming valid data. There are some Exhibition element
            # groups with empty subelements. Just ignore these. This doesn't
            # catch invalid groups where the DateBegin field is not populated
            # but for some reason there is data in the other fields. The
            # --verify function will catch these.
            continue
        else:
            return False
    return True


def select_ifexhib(config: Config, objelem, document):
    ymlvalue = document[Stmt.VALUE]  # we have tested that this exists
    elements = objelem.findall('./Exhibition')
    # print(f'{elements=}')
    selected = False
    if elements is None:
        return selected
    for element in elements:
        exhibitionnumber = element.find('./ExhibitionNumber')
        if exhibitionnumber is not None:
            if ymlvalue == str(exhibitionnumber.text):
                selected = True
                break
            else:
                continue
        # The following is the old method used before exhibition numbers were
        # included in the database.
        datebegin = element.find('./Date/DateBegin')
        if datebegin is None or not datebegin.text:
            # We are assuming valid data. There are some Exhibition element
            # groups with empty subelements. Just ignore these. This doesn't
            # catch invalid groups where the DateBegin field is not populated
            # but for some reason there is data in the other fields. The
            # --verify function in exhibition.py will catch these.
            continue
        else:
            datebegin = datefrommodes(datebegin.text)
        dateend = element.find('./Date/DateEnd')
        if dateend is not None:
            dateend = datefrommodes(dateend.text)
        exhibname = element.find('./ExhibitionName')
        if exhibname is not None:
            exhibname = exhibname.text
        place = element.find('./Place')
        if place is not None:
            place = place.text
        # print(f'{idnum=}:{datebegin=}')
        exhibition = ExhibitionTuple(DateBegin=datebegin,
                                     DateEnd=dateend,
                                     ExhibitionName=exhibname,
                                     Place=place
                                     )
        # print(cfg.exhibition_inv_dict)
        # print('ifexhib: {idnum}: {exhibition}')
        exhibnum = config.exhibition_inv_dict.get(exhibition)
        # print(f'{exhibnum=} {ymlvalue=}')
        if exhibnum == int(ymlvalue):
            selected = True
            break
    return selected


def select(config: Config, objelem, includes=None, exclude=False) -> bool:
    """
    :param config: the Config instance
    :param objelem: the Object element
    :param includes: A set or dict of id numbers of objects to be included
                     in the output CSV file. The list must be all normalized.
    :param exclude: Treat the includes list as an excludes list.
    :return: True if the Object element should be written out
    """
    # print('select')

    def striptext(txt):
        if txt is None:
            return ''
        return txt.strip()

    def getvalues():
        docvalue = document[Stmt.VALUE]  # we have tested that this exists
        if element is None:
            return docvalue, ''
        elttext = element.text  # element is from this document's xpath statement
        if elttext is None:
            return docvalue, ''
        if Stmt.CASE_SENSITIVE not in document:
            docvalue = docvalue.lower()
            elttext = elttext.lower()
        return docvalue, elttext

    selected = True
    idelem = objelem.find(config.record_id_xpath)
    idnum = normalize_id(idelem.text) if idelem is not None else None
    # print(f'{idnum=}')
    if idnum and exclude and includes:
        if idnum in includes:
            return False
    elif includes is not None:
        if not idnum or idnum not in includes:
            # print('select return false')
            return False
    for document in config.ctrl_docs:
        eltstr = document.get(Stmt.XPATH)
        if eltstr:
            element = objelem.find(eltstr)
        else:
            element = None
        command: str = document[Stmt.CMD]
        ifgroup: bool = Stmt.GROUP in document
        # print(f'{command=}')
        match command:
            case Cmd.IF:
                # select if element exists and has text
                if ifgroup:
                    # print('ifgroup')
                    if element is None:
                        text = None
                    else:
                        text = ''.join(element.itertext()).strip()
                        # print(text)
                    if not text:
                        selected = False
                else:
                    # select if element has text
                    if element is None or not striptext(element.text):
                        selected = False
            case Cmd.IFNOT:
                # select if element does not exist or does not have text
                if element is None:
                    continue
                if ifgroup:
                    text = ''.join(element.itertext()).strip()
                    if text:
                        selected = False
                elif element.text:
                    selected = False
            case Cmd.IFEQ:
                if element is None:
                    selected = False
                else:
                    ymlvalue, textvalue = getvalues()
                    if ymlvalue != textvalue:
                        selected = False
            case Cmd.IFNOTEQ:
                if element is not None:
                    ymlvalue, textvalue = getvalues()
                    if ymlvalue == textvalue:
                        selected = False
            case Cmd.IFATTRIB:
                attribute = document[Stmt.ATTRIBUTE]
                text = element.get(attribute)
                if not text:
                    selected = False
            case Cmd.IFATTRIBEQ:
                ymlvalue = document[Stmt.VALUE]  # we have tested that this exists
                attribute = document[Stmt.ATTRIBUTE]
                textvalue = element.get(attribute, default='')
                if ymlvalue != textvalue:
                    selected = False
            case Cmd.IFATTRIBNOTEQ:
                ymlvalue = document[Stmt.VALUE]  # we have tested that this exists
                attribute = document[Stmt.ATTRIBUTE]
                textvalue = element.get(attribute, default='')
                if ymlvalue == textvalue:
                    selected = False
            case Cmd.IFCONTAINS:
                ymlvalue, textvalue = getvalues()
                # print(f'{ymlvalue=}, {textvalue=}, {selected=}')
                if ymlvalue not in textvalue:
                    # print('setting selected false')
                    selected = False
            case Cmd.IFELT:  # if the element exists
                if element is None:
                    selected = False
                    if Stmt.REQUIRED in document:
                        print(f'*** Required text in {eltstr} is missing from'
                              f' {idnum}. Object excluded.', file=config.logfile)
            case Cmd.IFNOTELT:
                if element is not None:
                    selected = False
            case Cmd.IFANYEQ:
                elements = objelem.findall(eltstr)
                selected = False
                if elements is not None:
                    for element in elements:
                        ymlvalue, textvalue = getvalues()
                        if ymlvalue == textvalue:
                            selected = True
                            break
            case Cmd.IFNOTANYEQ:
                elements = objelem.findall(eltstr)
                if elements is not None:
                    for element in elements:
                        ymlvalue, textvalue = getvalues()
                        if ymlvalue == textvalue:
                            selected = False
                            break
            case Cmd.IFEXHIB:
                selected = select_ifexhib(config, objelem, document)
            case Cmd.IFNOEXHIB:
                selected = select_ifnoexhib(objelem)
            case _:
                print(f'Unrecognized command: {command}.')
        # print(f'{selected=}')
        if not selected:
            break
#
    # print(f'\nreturning {selected=}')
    return selected


def dump_document(document, logfile=sys.stdout):
    print('Document:', file=logfile)
    for stmt in document:
        print(f'     {stmt}: {document[stmt]}', file=logfile)
    print('     ---', file=logfile)


def validate_yaml_cfg(cfglist, allow_required=False, logfile=sys.stdout):
    valid = True
    for document in cfglist:
        # print('In validate_yaml_cfg')
        # dump_document(document, logfile=logfile)
        # Do not change this to valid_doc = Stmt.val.... to allow for more
        # tests before this one.
        valid_doc = True
        if not Stmt.validate_yaml_stmts(document):
            valid_doc = False
        if Stmt.CMD not in document:
            # Remember the column: statement creates a cmd: statement
            print(red('ERROR: cmd statement is missing.'), file=logfile)
            valid = False
            dump_document(document, logfile=logfile)
            break
        command = document[Stmt.CMD]
        if not Cmd.validate_yaml_cmd(command):
            valid_doc = False
        # These commands are mutually exclusive as they change the data in
        # incompatible ways.
        only_one = (Stmt.PERSON_NAME, Stmt.DATE, Stmt.NORMALIZE)
        if [True for s in only_one if s in document].count(True) > 1:
            print(red(f'ERROR: Only one of {", ".join(only_one)} allowed.'))
            valid_doc = False
        if command in Cmd.get_needxpath_cmds() and Stmt.XPATH not in document:
            print(red(f'ERROR: "xpath" statement missing, cmd: '
                  f'{command}'), file=logfile)
            valid_doc = False
        if command in Cmd.get_needvalue_cmds():
            if Stmt.VALUE not in document:
                print(red(f'ERROR: "value" statement is required for {command} command.'), file=logfile)
                valid_doc = False
        else:
            # The value: statement is optional for the location command.
            if Stmt.VALUE in document and command != Cmd.LOCATION:
                print(red(f'ERROR: "value" statement is not allowed for '
                          f'{command} command.'), file=logfile)
                valid_doc = False
        if command == Cmd.LOCATION:
            if Stmt.LOCATION_TYPE not in document:
                print(red('ERROR: "location_type:" statement is required for "location" command.'))
                valid_doc = False
            elif document[Stmt.LOCATION_TYPE] == 'move_to_normal':
                if Stmt.VALUE in document:
                    print(red('ERROR: "value:" statement is not allowed for "move_to_normal" '
                              'location_type'))
                    valid_doc = False
            elif not ((Stmt.LOCATION_COLUMN in document) != (Stmt.VALUE in document)):
                print(document)
                print(red('ERROR: One of "location_column:" or "value:" statement is required for "location" command.'))
                valid_doc = False
        if command in (Cmd.ATTRIB, Cmd.IFATTRIB, Cmd.IFATTRIBEQ, Cmd.IFATTRIBNOTEQ):
            if Stmt.ATTRIBUTE not in document:
                print(red(f'ERROR: "attribute" statement is required for '
                          f'{command} command.'), file=logfile)
                valid_doc = False
        if command not in Cmd.get_control_cmds():
            # for csv2xml.py allow required on a column command
            if Stmt.REQUIRED in document:
                if not (command == Cmd.COLUMN and allow_required):
                    print(red(f'ERROR: "required" not allowed for {command} '
                          f'command. Use an "if" command.'), file=logfile)
                    valid_doc = False
        if Stmt.INSERT_AFTER in document and document[Stmt.INSERT_AFTER].startswith('.'):
            print(red(f'ERROR: "insert_after" statement must be a simple tag name, not an '
                      f'xpath. title: {document[Stmt.TITLE]}'))
            valid_doc = False
        if Stmt.ELEMENT in document and ' ' in document[Stmt.ELEMENT]:
            trace(1, 'Cannot create element with embedded spaces, title: {}', document[Stmt.TITLE])
            valid_doc = False
        if Stmt.IF_TEMPLATE in document and Stmt.IF_OTHER_COLUMN in document:
            trace(1, 'Cannot have both if_template and if_other_column: {}', document[Stmt.TITLE])
            valid_doc = False
        if not valid_doc:
            valid = False
            dump_document(document, logfile=logfile)
    return valid


def yaml_error(document, logfile, dump, text):
    """

    :param document:
    :param logfile:
    :param dump: True if we already dumped the document because verbose was set
    :param text:
    :return:
    """
    if not dump:
        dump_document(document, logfile=logfile)
    print(red(text))
    sys.exit(-1)


def _read_yaml_cfg(cfgf, dump: bool = False, logfile=sys.stdout):
    """
    Called by the Config constructor. Return the YAML documents with minor
    additions.

    :param cfgf: The YAML file specifying the configuration. Might be None
                 for an empty document, like trailing "---". An empty Config
                 may be used to get the default values. You can specify a file-like
                 object or a string containing a file name.
    :param dump: if True, dump YAML documents as processed.
    :return: A list of dicts, each of which is a YAML document. If the config
             file was not specified on the command line, then return an empty
             list.
    """
    if cfgf is None:
        return []
    must_close = False
    if type(cfgf) is str:
        must_close = True
        cfgf = open(cfgf)
    try:
        config = [c for c in yaml.load_all(cfgf) if c is not None]
    except ruamel.yaml.constructor.DuplicateKeyError as e:
        print(e.args)
        sys.exit()
    titles = set()
    num_location_cmds = 0
    for document in config:
        for key in document:
            if document[key] is None:
                document[key] = ''
            document[key] = str(document[key]).strip()
        if dump:
            dump_document(document, logfile=logfile)
        if Stmt.CMD in document:
            if Stmt.COLUMN in document:
                yaml_error(document, logfile, dump,
                           'A document cannot have both "cmd:" and "column:" statements.')
            if document[Stmt.CMD] == Cmd.LOCATION:
                if num_location_cmds:
                    yaml_error(document, logfile, dump,
                               'No more than one "location" command is allowed')
                num_location_cmds += 1
        elif Stmt.COLUMN in document:
            document[Stmt.CMD] = Cmd.COLUMN  # Fake the "cmd: column" statement
            if document[Stmt.COLUMN]:  # if the column statement has a parameter
                if Stmt.TITLE not in document:
                    document[Stmt.TITLE] = document[Stmt.COLUMN]
                else:
                    yaml_error(document, logfile, dump,
                               'A document cannot have a title in the "column:" statement '
                               'and a "title:" statement.')
        else:
            yaml_error(document, logfile, dump, '"cmd" statement missing from document.')
        cmd = document[Stmt.CMD]
        if cmd == Cmd.LOCATION:
            if Stmt.TITLE not in document:
                if Stmt.LOCATION_COLUMN in document:
                    document[Stmt.TITLE] = document[Stmt.LOCATION_COLUMN]
                else:
                    document[Stmt.TITLE] = 'Location'
        if cmd in Cmd.get_control_cmds():
            continue
        if Stmt.XPATH not in document:
            continue  # error will be caught later
        # Specify the column title. If the title isn't specified in the doc,
        # construct the title from the trailing element name from the xpath
        # statement. The validate_yaml_cfg function checks that the xpath
        # statement is there if needed.
        #
        if Stmt.PARENT_PATH in document and Stmt.ELEMENT not in document:
            xpath = document[Stmt.XPATH]
            element = xpath.split('/')[-1]  # trailing element name
            element = element.split('[')[0]
            document[Stmt.ELEMENT] = element

        if Stmt.TITLE not in document:
            target = document[Stmt.XPATH]
            # print('target', target)
            attribute = document.get(Stmt.ATTRIBUTE)
            h = target.split('/')[-1]  # trailing element name
            target = h.split('[')[0]  # strip trailing [@xyz='def']
            # Handle the edge case where the element is not specified and the
            # title contains the attribute name.
            if attribute:
                target += '@' + attribute
            elif cmd == Cmd.COUNT:
                target = f'{target}(n)'
            document[Stmt.TITLE] = target
        if document[Stmt.TITLE] in titles:
            raise ValueError(f'Duplicate title "{document[Stmt.TITLE]}"')
        titles.add(document[Stmt.TITLE])
        # dump_document(document, logfile=logfile)
        if Stmt.COLUMN_TITLE not in document:
            document[Stmt.COLUMN_TITLE] = document[Stmt.TITLE]
    if must_close:
        cfgf.close()
    return config


def yaml_fieldnames(config):
    """
    :param config: The Config
    :return: a list of column headings extracted from the column-generating
    statements.
    """
    hdgs = []
    if not config.skip_number:
        hdgs.append('Serial')  # hardcoded first entry
    for doc in config.col_docs:
        hdgs.append(doc[Stmt.TITLE])
    return hdgs


def _splitid(idstr: str, m: re.Match) -> tuple[str, int, int, int]:
    """
    Subroutine to function expand_one_idnum.

    Handle the case of JB121-24.

    :return: prefix = "JB1"
             variablepart: int = 21
             intsecondidnum: int = 24
             len(variablepart) = 2
    """
    if m[3] and m[1] != m[3]:
        raise ValueError(f'{idstr} first "{m[1]}" and second "{m[3]}"    prefix must match')
    prefix = m[1]  # will be updated later if 2nd # is shorter than 1st #
    lenprefix = len(prefix)
    firstidnum = m[2]
    intsecondidnum = int(m[4])  # the numbers after the '-'
    # lenfirstid will change if the second # is shorter than the first
    lenfirstid = len(firstidnum)
    lenlastid = len(m[4])
    lenfixedpart = max(lenfirstid - lenlastid, 0)
    # In a case like SH21-4, the fixed part will be the leading part of the
    # number, in this case "2".
    fixedpart = idstr[lenprefix:lenprefix + lenfixedpart]
    variablepart = idstr[lenprefix + lenfixedpart:lenprefix + lenfirstid]
    prefix += fixedpart
    intvariablepart = int(variablepart)
    if intvariablepart >= intsecondidnum:
        raise ValueError(f'{idstr} first number must be less than last number')
    return prefix, intvariablepart, intsecondidnum, len(variablepart)


def _expand_one_idnum(idstr: str) -> list[str]:
    """
    :param idstr: An accession number or a range of numbers. If it is a range,
    indicated by a hyphen or ampersand anywhere in the string, the format of
    the number is as follows. "+" may be used instead of "&".:
        idstr ::= idnum | rangestr | liststr
        idnum ::= string without '-', '/', or '&'
        rangestr ::= prefix-suffix | prefix/suffix
        liststr ::=  prefix&suffix | liststr&suffix
        prefix ::= text<n digits>
        suffix ::= <n digits>
        The suffix is a string of digits terminating the idstr.
        The prefix consists of any text (possibly including trailing digits).
        An idnum is a single complete accession number. It might be passed to
        expand_one_idnum if expand_idnum is called with a comma-delimited list.
        Note: white space is removed from the idnum before parsing.

    :return: A list containing zero or more idnums. If idnum is just a single
    number, then it will be returned inside a list. If there is an error,
    an empty list will be returned. If a range is specified, then multiple
    idnums will be returned in the list. If a second suffix rather than a
    range is given, specified by an "&", then two accession numbers are returned.

    Examples:
        JB021-024 or JB021-24 or JB021/24. These produce identical results:
            ['JB021', 'JB022', 'JB023', 'JB024']
        JB021&026&033 returns:
            ['JB021', 'JB026', 'JB033']

    It is unnecessary but allowed to have a prefix on the part following the
    separator:
        JB001-JB002
        LDHRM.2022.1-LDHRM.2022.3

    For the '&' separator, the prefix is not allowed following the separator.
    """

    jlist = []
    idstr = ''.join(idstr.split())  # remove all whitespace
    if '-' in idstr or '/' in idstr:  # if ID is actually a range like JB021-23
        if re.search(r'[&+]', idstr):
            raise ValueError(f'Bad accession number list: cannot contain both'
                             f' "-" and "&" or "+": "{idstr}"')
        if m := re.match(r'''(.+?)  # prefix like "JB" or "LDHRM.2024."
                             (\d+)  # number up to the separator
                             [-/]   # the separator can be "-" or "/"
                             (.*?)  # possibly a prefix on the second part
                             (\d+)$ # the trailing number
                             ''', idstr, flags=re.VERBOSE):
            prefix, num1, num2, lenvariablepart = _splitid(idstr, m)
            try:
                for suffix in range(num1, num2 + 1):
                    newidnum = f'{prefix}{suffix:0{lenvariablepart}}'
                    jlist.append(newidnum)
            except ValueError:
                raise ValueError(f'Bad accession number, contains "-" but not '
                                 f'well formed: {m.groups()}')
        else:
            raise ValueError('Bad accession number, failed pattern match:', idstr)
    elif re.search(r'[&+]', idstr):
        parts = re.split(r'[&+]', idstr)
        head = parts[0]
        jlist.append(head)
        m = re.match(r'(.+?)(\d+)$', head)
        # prefix will be everything up to the trailing number. So for:
        #   JB001 -> JB
        #   LDHRM.2023.1 -> LDHRM.2023.
        prefix = m[1]
        for tail in parts[1:]:
            if not tail.isnumeric():
                raise ValueError(f'Extension numbers must be numeric: "{idstr}"')
            jlist.append(prefix + tail)

    else:
        # It's just a single accession number.
        jlist.append(idstr)
    return jlist


def expand_idnum(idnumstr: str, normalize=False) -> list[str]:
    """
    Expand an idnumstr to a list of idnums.
    :param idnumstr: (See expand_one_idnum for the definition of idstr)
        idnumstr ::= idstr | idstr,idnumstr
    :param normalize: convert the idnums to normalized form
    :return: list of idnums
    """
    idstrlist = idnumstr.split(',')
    rtnlist = []
    for idstr in idstrlist:
        # _expand_one_idnum returns a list. Append the members of that list.
        rtnlist += _expand_one_idnum(idstr)
    if normalize:
        rtnlist = [normalize_id(idnum) for idnum in rtnlist]
    return rtnlist
