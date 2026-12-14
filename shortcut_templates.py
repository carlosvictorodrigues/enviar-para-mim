"""Dois modelos determinísticos. Este módulo não lê configurações nem dados do usuário."""

import plistlib
import uuid

NAMES = {"send": "EPM Enviar", "read": "EPM Receber"}
PROFILE = "EnviarParaMim-v3.txt"
INPUT = {"Type": "ExtensionInput"}
HOST = r"http://[a-zA-Z0-9-]+\.[a-zA-Z0-9.-]+\.ts\.net:41853/"
CONTENT = [
    "WF" + n + "ContentItem"
    for n in (
        "String",
        "URL",
        "Image",
        "PhotoMedia",
        "PDF",
        "GenericFile",
        "AVAsset",
        "RichText",
        "SafariWebPage",
        "Article",
        "Contact",
        "Location",
        "PhoneNumber",
        "EmailAddress",
        "MapLink",
        "Dictionary",
        "Number",
        "Date",
    )
]


def attachment(value):
    return {"WFSerializationType": "WFTextTokenAttachment", "Value": value}


def text(value):
    data = (
        {"string": value}
        if isinstance(value, str)
        else {"string": "\ufffc", "attachmentsByRange": {"{0, 1}": value}}
    )
    return {"WFSerializationType": "WFTextTokenString", "Value": data}


def template(kind, *, backup=False):
    actions = []
    name = NAMES[kind]
    profile = "EnviarParaMim-v3-reserva.txt" if backup else PROFILE

    def uid(prefix):
        return str(
            uuid.uuid5(uuid.NAMESPACE_OID, f"epm:1:{name}:{prefix}:{len(actions)}")
        ).upper()

    def action(op, **params):
        ref = uid(op)
        params["UUID"] = ref
        actions.append(
            {
                "WFWorkflowActionIdentifier": "is.workflow.actions." + op,
                "WFWorkflowActionParameters": params,
            }
        )
        return {"Type": "ActionOutput", "OutputUUID": ref}

    def begin(value, condition=100):
        group = uid("group")
        action(
            "conditional",
            GroupingIdentifier=group,
            WFControlFlowMode=0,
            WFCondition=condition,
            WFInput={"Type": "Variable", "Variable": attachment(value)},
        )
        return group

    def end(group):
        return action("conditional", GroupingIdentifier=group, WFControlFlowMode=2)

    def require(value, message):
        g = begin(value, 101)
        action("alert", WFAlertActionMessage=message, WFAlertActionCancelButtonShown=False)
        action("exit")
        end(g)

    def validated(value, path):
        matched = action(
            "text.match",
            text=text(value),
            WFMatchTextPattern="^" + HOST + path + r"/[A-Za-z0-9_-]{43}$",
        )
        require(matched, "Endereço inválido. Leia o QR do PC novamente.")
        # WFURL espera texto com uma variável embutida. Um anexo avulso
        # deixa o campo vazio no editor do iPhone.
        return text(action("url", WFURLActionURL=text(matched)))

    def getkey(data, key):
        return action(
            "getvalueforkey",
            WFInput=attachment(data),
            WFDictionaryKey=key,
            WFGetDictionaryValueType="Value",
        )

    def read_profile():
        file = action(
            "documentpicker.open",
            WFGetFilePath=profile,
            WFFileErrorIfNotFound=False,
            WFShowFilePicker=False,
        )
        require(
            file, "Não encontrei a configuração. Abra Configurar iPhone e leia o primeiro QR."
        )
        contents = action("detect.text", WFInput=attachment(file))
        return action("detect.dictionary", WFInput=attachment(contents))

    if kind == "read":
        # O botão do painel chama Receber com uma URL temporária. O gesto não passa entrada.
        configure = begin(INPUT)
        url = validated(INPUT, "activate")
        host = action("geturlcomponent", WFURL=url, WFURLComponent="Host")
        action(
            "alert",
            WFAlertActionTitle="Configurar os dois atalhos com este PC?",
            WFAlertActionMessage=text(host),
            WFAlertActionCancelButtonShown=True,
        )
        data = action("downloadurl", WFURL=url, WFHTTPMethod="GET")
        dictionary = action("detect.dictionary", WFInput=attachment(data))
        receipt = getkey(dictionary, "epm")
        require(receipt, "Configuração expirada. Leia um novo QR no PC.")
        action(
            "documentpicker.save",
            WFInput=attachment(data),
            WFAskWhereToSave=False,
            WFFileDestinationPath=profile,
            WFSaveFileOverwrite=True,
        )
        # O iOS pode ajustar a extensão ao salvar. Testar a leitura pelo nome
        # que os dois atalhos realmente usarão antes de anunciar a conclusão.
        saved = read_profile()
        required = ["send", "read"]
        if backup:
            required.extend(("selector", "sendBackup", "readBackup"))
        for field in required:
            require(getkey(saved, field), "Configuração incompleta. Leia um novo QR no PC.")
        action(
            "alert",
            WFAlertActionMessage="Atalhos configurados. Agora teste com um texto.",
            WFAlertActionCancelButtonShown=False,
        )
        action("exit")
        end(configure)

    config = read_profile()
    if backup:
        # Só a variante de reserva contém uma dependência externa.
        route = getkey(config, "selector")
        online = action(
            "runworkflow",
            WFWorkflowName="EPM Online",
            WFWorkflow={"workflowName": "EPM Online", "isSelf": False},
            WFInput=attachment(route),
        )
        test = begin(online)
        getkey(config, kind)
        action("conditional", GroupingIdentifier=test, WFControlFlowMode=1)
        getkey(config, kind + "Backup")
        endpoint = end(test)
    else:
        endpoint = getkey(config, kind)
    url = validated(endpoint, "s" if kind == "send" else "c")
    if kind == "send":

        def post(value):
            item = {
                "WFItemType": 5,
                "WFKey": text("item"),
                "WFValue": {
                    "WFSerializationType": "WFTokenAttachmentParameterState",
                    "Value": attachment(value),
                },
            }
            form = {
                "WFSerializationType": "WFDictionaryFieldValue",
                "Value": {"WFDictionaryFieldValueItems": [item]},
            }
            response = action(
                "downloadurl",
                WFURL=url,
                WFHTTPMethod="POST",
                WFHTTPBodyType="Form",
                WFFormValues=form,
            )
            require(getkey(response, "ok"), "O PC não confirmou o envio. Confira o histórico.")

        # O gesto e o botão de execução não recebem uma entrada compartilhada.
        # Mantenha o objeto original em cada ramo, inclusive imagens e arquivos.
        direct = begin(INPUT, 101)
        copied = action("getclipboard")
        require(copied, "Copie um texto, uma imagem ou um arquivo antes de enviar.")
        post(copied)
        action("conditional", GroupingIdentifier=direct, WFControlFlowMode=1)
        post(INPUT)
        end(direct)
        action("nothing")
    else:
        data = action("downloadurl", WFURL=url, WFHTTPMethod="GET")
        require(data, "Nada para copiar. Confira a área de transferência do PC.")
        action("setclipboard", WFInput=attachment(data), WFLocalOnly=True)
        action("nothing")
    obj = {
        "WFWorkflowName": name,
        "WFWorkflowClientVersion": "2600.0.0.1",
        "WFWorkflowMinimumClientVersion": 900,
        "WFWorkflowMinimumClientVersionString": "900",
        "WFWorkflowTypes": ["ActionExtension", "WFWorkflowTypeShowInSearch"]
        if kind == "send"
        else ["WFWorkflowTypeShowInSearch"],
        "WFWorkflowHasShortcutInputVariables": True,
        "WFWorkflowNoInputBehavior": {},
        "WFWorkflowInputContentItemClasses": CONTENT,
        "WFWorkflowImportQuestions": [],
        "WFWorkflowOutputContentItemClasses": [],
        "WFWorkflowIcon": {
            "WFWorkflowIconGlyphNumber": 59511,
            "WFWorkflowIconStartColor": 4271458815 if kind == "send" else 463140863,
        },
        "WFWorkflowActions": actions,
    }
    return plistlib.dumps(obj, fmt=plistlib.FMT_XML, sort_keys=True)
