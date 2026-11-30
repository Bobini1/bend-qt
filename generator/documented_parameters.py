"""Qt 6.12 declaration parameters named only in the implementation or QDoc."""
import re


# Some headers omit names even when the corresponding Qt documentation names
# the argument. Match the native signature so unrelated overloads are untouched.
NAMES = {
    # qtbase/src/gui/util/qvalidator.cpp, QValidator::validate QDoc
    ('QValidator', 'validate(QString&,int&)const'): ('input', 'pos'),
    # qtbase/src/widgets/widgets/qsplitter.cpp
    ('QSplitter', 'getRange(int,int*,int*)const'): ('index', 'min', 'max'),
    # qtdeclarative/src/quick/items/qquickitem.cpp
    ('QQuickItem', 'itemTransform(QQuickItem*,bool*)const'): ('other', 'ok'),
    # qtremoteobjects/src/remoteobjects/qconnectionfactories.cpp
    ('QtROIoDeviceBase', 'read(QtRemoteObjects::QRemoteObjectPacketTypeEnum&,QString&)'): ('type', 'name'),
    # qtbase/src/corelib/text/qstring.cpp, stream extraction QDoc
    ('QDataStream', 'operator>>(QString&)'): ('string',),
    # The readBytes adapter copies Qt's allocated char *s into an owned QByteArray.
    ('QDataStream', 'readBytes(char*&,qint64&)'): ('bytes', 'len'),
    ('QDataStream', 'readBytes(char*&,uint&)'): ('bytes', 'len'),
}


def source_names(function):
    names = [a.get('name', '') for a in function['arguments']]
    documented = NAMES.get((function.get('declaring_class'), function.get('minimal_signature')))
    if documented:
        return [supplied if supplied and not re.fullmatch(r'arg__\d+', supplied) else fallback
                for supplied, fallback in zip(names, documented, strict=True)]
    return names
